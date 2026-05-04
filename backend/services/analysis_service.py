"""
Analysis service - orchestrates the video analysis pipeline as background tasks
"""
import asyncio
import logging
import json
from typing import Optional, Dict, Set
from fastapi import WebSocket

from services.session_manager import AnalysisSession, SessionManager

logger = logging.getLogger(__name__)


class AnalysisService:
    """Orchestrates analysis pipeline with WebSocket progress updates"""

    def __init__(self, session_manager: SessionManager):
        self.session_manager = session_manager
        self._websockets: Dict[str, Set[WebSocket]] = {}

    def register_websocket(self, session_id: str, ws: WebSocket):
        if session_id not in self._websockets:
            self._websockets[session_id] = set()
        self._websockets[session_id].add(ws)

    def unregister_websocket(self, session_id: str, ws: WebSocket):
        if session_id in self._websockets:
            self._websockets[session_id].discard(ws)
            if not self._websockets[session_id]:
                del self._websockets[session_id]

    async def _notify(self, session_id: str, data: dict):
        """Send progress update to all connected WebSocket clients."""
        # Iterate over a snapshot copy to avoid RuntimeError from concurrent
        # connect/disconnect modifying the set while we iterate.
        ws_snapshot = set(self._websockets.get(session_id, set()))
        dead = set()
        for ws in ws_snapshot:
            try:
                await ws.send_json(data)
            except Exception:
                dead.add(ws)
        if dead and session_id in self._websockets:
            self._websockets[session_id] -= dead

    async def run_detection(self, session: AnalysisSession):
        """Run motion detection on uploaded video"""
        import config
        from core.video_processor import VideoProcessor
        from core.motion_detector import MotionDetector

        session.task_status = "running"
        session.task_message = "Detecting movements..."
        await self._notify(session.id, {"type": "progress", "message": "Detecting movements..."})

        def _detect():
            with VideoProcessor(session.video_path) as vp:
                frames = list(vp.extract_frames(sample_rate=1))
                fps = vp.fps

            detector = MotionDetector()
            segments = detector.segment_video(frames, fps)
            segments = detector.merge_close_segments(segments)
            return segments

        try:
            segments = await asyncio.to_thread(_detect)
            session.segments = segments
            session.task_status = "complete"
            session.task_message = f"Detected {len(segments)} segments"
            # Persist segments to DB
            from services.db_service import save_segments
            try:
                await asyncio.to_thread(save_segments, session.id, segments)
            except Exception as db_err:
                logger.warning("could not persist segments: %s", db_err)
            await self._notify(session.id, {
                "type": "complete",
                "message": f"Detected {len(segments)} segments"
            })
            return segments
        except Exception as e:
            logger.exception("detection failed session=%s", session.id)
            session.task_status = "error"
            session.task_message = "Motion detection failed"
            await self._notify(session.id, {"type": "error", "message": "Motion detection failed"})
            raise

    async def run_analysis(self, session: AnalysisSession):
        """Run AI analysis on detected segments"""
        import config
        from core.gemini_analyzer import GSDAnalyzer
        from core.gsd_matcher import MovementMatcher
        from core.video_processor import VideoProcessor, frame_to_base64
        from core.hand_tracker import HandTracker, analyze_frames_for_hand_info
        from core.learning_system import get_learning_system
        from core.gsd_matcher import AnalyzedMovement

        session.task_status = "running"
        segments = session.segments
        settings = session.settings
        use_video_clips = settings.get("analysis_mode", "video_clips") == "video_clips"
        # Features are always enabled (hardcoded)
        use_hand_tracking = True
        detect_multi = True
        use_learning = True

        session.task_total = len(segments)
        session.task_current = 0

        # Get API key
        if config.API_PROVIDER == "groq":
            api_key = config.GROQ_API_KEY
        else:
            api_key = config.GEMINI_API_KEY

        def _analyze_segment(analyzer, matcher, vp, segment, hand_tracker, learning, i):
            """Analyze a single segment (runs in thread)"""
            segment_info = segment.to_dict()
            features_used = []
            if use_video_clips:
                features_used.append("video")
            if use_hand_tracking:
                features_used.append("hands")
            if detect_multi:
                features_used.append("multi")

            # Hand tracking
            hand_tracking_info = None
            if use_hand_tracking and hand_tracker:
                segment_frames = vp.extract_segment(segment.start_frame, segment.end_frame)
                if segment_frames:
                    hand_tracking_info = analyze_frames_for_hand_info(segment_frames)

            # AI analysis
            if use_video_clips:
                result = analyzer.analyze_video_clip(
                    session.video_path,
                    segment.start_time, segment.end_time,
                    segment_info,
                    hand_tracking_info=hand_tracking_info,
                    detect_multi_movements=detect_multi
                )
                # Fallback to frames if video clip fails
                if 'error' in result and 'use frame analysis' in result.get('error', '').lower():
                    segment_frames = vp.extract_segment(segment.start_frame, segment.end_frame)
                    step = max(1, len(segment_frames) // 6)
                    sample_frames = segment_frames[::step][:8]
                    frames_b64 = [frame_to_base64(f) for f in sample_frames]
                    del sample_frames               # free numpy arrays immediately
                    result = analyzer.analyze_frames(
                        frames_b64, segment_info,
                        hand_tracking_info=hand_tracking_info,
                        detect_multi_movements=detect_multi
                    )
                    del frames_b64                  # free base64 strings after API call
            else:
                segment_frames = vp.extract_segment(segment.start_frame, segment.end_frame)
                step = max(1, len(segment_frames) // 6)
                sample_frames = segment_frames[::step][:8]
                del segment_frames                  # free full frame list, keep only samples
                frames_b64 = [frame_to_base64(f) for f in sample_frames]
                del sample_frames
                result = analyzer.analyze_frames(
                    frames_b64, segment_info,
                    hand_tracking_info=hand_tracking_info,
                    detect_multi_movements=detect_multi
                )
                del frames_b64

            # Learning system boost
            if use_learning and learning and 'suggested_codes' in result:
                result['suggested_codes'] = learning.get_suggestions_boost(
                    result.get('movement_description', ''),
                    result.get('hand_usage', 'unknown'),
                    segment.duration,
                    result['suggested_codes']
                )

            # Process result
            if 'error' in result:
                movement = AnalyzedMovement(
                    segment_id=segment.segment_id,
                    start_time=segment.start_time,
                    end_time=segment.end_time,
                    duration=segment.duration,
                    movement_description="Analysis failed - " + result.get('error', 'Unknown error'),
                    hand_usage="unknown"
                )
            else:
                movement = matcher.process_ai_result(segment.segment_id, segment_info, result)

            return movement, features_used

        try:
            analyzer = GSDAnalyzer(api_key)
            matcher = MovementMatcher()
            learning = get_learning_system() if use_learning else None
            hand_tracker = HandTracker() if use_hand_tracking else None
            movements = []

            with VideoProcessor(session.video_path) as vp:
                for i, segment in enumerate(segments):
                    session.task_current = i + 1
                    session.task_progress = (i + 1) / len(segments)
                    session.task_message = f"Analyzing segment {i+1}/{len(segments)}"

                    await self._notify(session.id, {
                        "type": "progress",
                        "current": i + 1,
                        "total": len(segments),
                        "message": f"Analyzing segment {i+1}/{len(segments)}"
                    })

                    movement, features = await asyncio.to_thread(
                        _analyze_segment, analyzer, matcher, vp,
                        segment, hand_tracker, learning, i
                    )
                    movements.append(movement)

                    # Checkpoint: persist each movement immediately so no
                    # progress is lost if the AI call fails mid-way.
                    from services.db_service import save_single_movement
                    try:
                        await asyncio.to_thread(save_single_movement, session.id, movement)
                    except Exception as ckpt_err:
                        logger.warning("checkpoint save failed: %s", ckpt_err)

                    # Cancellation check — user disconnected or requested cancel
                    if session.cancel_event.is_set():
                        logger.info("analysis cancelled by client session=%s after %d/%d segments",
                                    session.id, i + 1, len(segments))
                        session.task_status = "error"
                        session.task_message = "Analysis cancelled"
                        await self._notify(session.id, {"type": "error", "message": "Analysis cancelled"})
                        return movements

            if hand_tracker:
                hand_tracker.close()

            session.movements = movements
            session.analysis_complete = True
            session.task_status = "complete"
            session.task_message = f"Analyzed {len(movements)} movements"

            # Persist movements to DB and mark session complete
            from services.db_service import save_movements, update_session_complete
            try:
                await asyncio.to_thread(save_movements, session.id, movements)
                await asyncio.to_thread(update_session_complete, session.id, True)
            except Exception as db_err:
                logger.warning("could not persist movements: %s", db_err)

            await self._notify(session.id, {
                "type": "complete",
                "message": f"Analyzed {len(movements)} movements",
                "movements_count": len(movements)
            })

            return movements

        except Exception as e:
            logger.exception("analysis failed session=%s", session.id)
            session.task_status = "error"
            session.task_message = "Analysis failed"
            await self._notify(session.id, {"type": "error", "message": "Analysis failed"})
            raise

    async def run_full_analysis(self, session: AnalysisSession):
        """
        New pipeline: send full video to Gemini and get a chronological list
        of individual GSD elements. Replaces detect + analyze in one pass.
        """
        import config
        from core.gemini_full_video_analyzer import FullVideoGSDAnalyzer
        from core.gsd_matcher import AnalyzedMovement, ReviewStatus, MovementMatcher
        from core.learning_system import get_learning_system

        session.task_status = "running"
        session.task_total = 1
        session.task_current = 0
        session.task_progress = 0.0
        session.task_message = "Preparing video for AI analysis..."
        await self._notify(session.id, {
            "type": "progress",
            "message": "Preparing video for AI analysis...",
            "current": 0, "total": 1
        })

        api_key = config.GEMINI_API_KEY

        # Get video duration from session metadata
        duration = 0
        if hasattr(session, 'video_metadata') and session.video_metadata:
            duration = session.video_metadata.get('duration_seconds', 0)
        if not duration:
            # Fallback: read duration from video file
            import cv2
            cap = cv2.VideoCapture(session.video_path)
            fps = cap.get(cv2.CAP_PROP_FPS)
            frame_count = cap.get(cv2.CAP_PROP_FRAME_COUNT)
            cap.release()
            if fps > 0:
                duration = frame_count / fps

        def _run_analysis():
            analyzer = FullVideoGSDAnalyzer(api_key)
            return analyzer.analyze_full_video(session.video_path, duration)

        try:
            # Phase 1: AI analysis
            session.task_message = "AI is analyzing the full video..."
            await self._notify(session.id, {
                "type": "progress",
                "message": "AI is analyzing the full video...",
                "current": 0, "total": 1
            })

            elements = await asyncio.to_thread(_run_analysis)

            if not elements:
                raise ValueError("AI returned no GSD elements. The video may be too short or unclear.")

            # Phase 2: Convert to AnalyzedMovement objects
            session.task_message = f"Processing {len(elements)} GSD elements..."
            await self._notify(session.id, {
                "type": "progress",
                "message": f"Processing {len(elements)} GSD elements...",
                "current": 1, "total": 1
            })

            matcher = MovementMatcher()
            learning = get_learning_system()
            movements = []

            for i, elem in enumerate(elements):
                # Build ai_suggestions list
                ai_suggestions = [
                    {
                        'code': elem['gsd_code'],
                        'description': elem.get('description', ''),
                        'confidence': elem.get('confidence', 0.5),
                        'reasoning': 'AI primary suggestion from full-video analysis',
                        'time_tmu': 0,
                    }
                ]
                # Add alternatives
                for alt in elem.get('alternative_codes', []):
                    ai_suggestions.append({
                        'code': alt.get('code', ''),
                        'description': alt.get('reason', ''),
                        'confidence': max(0.1, elem.get('confidence', 0.5) - 0.15),
                        'reasoning': alt.get('reason', ''),
                        'time_tmu': 0,
                    })

                # Enrich TMU values from GSD database
                for suggestion in ai_suggestions:
                    code = suggestion['code']
                    for gsd_entry in matcher.db.codes:
                        if gsd_entry.get('code') == code:
                            suggestion['time_tmu'] = gsd_entry.get('time_tmu') or 0
                            if not suggestion['description'] or suggestion['description'] == suggestion.get('reasoning', ''):
                                suggestion['description'] = gsd_entry.get('description', suggestion['description'])
                            break

                # Learning system boost
                if learning and ai_suggestions:
                    ai_suggestions = learning.get_suggestions_boost(
                        elem.get('description', ''),
                        elem.get('hand_usage', 'unknown'),
                        elem['end_time'] - elem['start_time'],
                        ai_suggestions
                    )

                movement = AnalyzedMovement(
                    segment_id=i,
                    start_time=elem['start_time'],
                    end_time=elem['end_time'],
                    duration=round(elem['end_time'] - elem['start_time'], 3),
                    movement_description=elem.get('description', ''),
                    hand_usage=elem.get('hand_usage', 'unknown'),
                    ai_suggestions=ai_suggestions,
                )

                # Assign top suggestion but always PENDING for human review
                if movement.ai_suggestions:
                    top = movement.ai_suggestions[0]
                    movement.assigned_code = top['code']
                    movement.assigned_tmu = top.get('time_tmu', 0)
                    movement.confidence = top['confidence']
                movement.status = ReviewStatus.PENDING

                movements.append(movement)

            # Store results
            session.segments = []  # No OpenCV segments in new flow
            session.movements = movements
            session.analysis_complete = True
            session.task_status = "complete"
            session.task_current = 1
            session.task_progress = 1.0
            session.task_message = f"Identified {len(movements)} GSD elements"

            # Persist to DB
            from services.db_service import save_movements, update_session_complete
            try:
                await asyncio.to_thread(save_movements, session.id, movements)
                await asyncio.to_thread(update_session_complete, session.id, True)
            except Exception as db_err:
                logger.warning("could not persist movements: %s", db_err)

            await self._notify(session.id, {
                "type": "complete",
                "message": f"Identified {len(movements)} GSD elements",
                "movements_count": len(movements)
            })

            return movements

        except Exception as e:
            logger.exception("full analysis failed session=%s", session.id)
            session.task_status = "error"
            session.task_message = "Full analysis failed"
            await self._notify(session.id, {"type": "error", "message": "Full analysis failed"})
            raise

    async def generate_annotated_video(self, session: AnalysisSession, options: dict):
        """Generate annotated video as background task"""
        from core.video_annotator import create_annotated_video

        session.task_status = "running"
        session.task_message = "Generating annotated video..."
        await self._notify(session.id, {"type": "progress", "message": "Generating annotated video..."})

        def _generate():
            return create_annotated_video(
                session.video_path,
                session.movements,
                show_skeleton=options.get("show_skeleton", True),
                show_annotations=options.get("show_annotations", True),
                apply_slowdown=options.get("apply_slowdown", True)
            )

        try:
            path = await asyncio.to_thread(_generate)
            session.annotated_video_path = path
            session.task_status = "complete"
            session.task_message = "Annotated video ready"
            # Persist annotated video path to DB
            from services.db_service import update_session_annotated_path
            try:
                await asyncio.to_thread(update_session_annotated_path, session.id, path)
            except Exception as db_err:
                logger.warning("could not persist annotated path: %s", db_err)
            await self._notify(session.id, {"type": "complete", "message": "Annotated video ready"})
            return path
        except Exception as e:
            logger.exception("annotated video generation failed session=%s", session.id)
            session.task_status = "error"
            session.task_message = "Video generation failed"
            await self._notify(session.id, {"type": "error", "message": "Video generation failed"})
            raise
