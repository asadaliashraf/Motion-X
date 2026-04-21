"""
Video Annotator Module for Motion X
Creates annotated videos with hand skeleton, GSD codes, and efficiency analysis
Supports MediaPipe Tasks API (0.10.x+) and legacy Solutions API
"""
import cv2
import numpy as np
from typing import List, Dict, Optional, Tuple
import tempfile
import os
import subprocess
from dataclasses import dataclass

# Handle MediaPipe - try new Tasks API first, then legacy Solutions
MEDIAPIPE_MODE = None  # "tasks", "solutions", or None

try:
    import mediapipe as mp
    # Try new Tasks API (MediaPipe 0.10.x+)
    from mediapipe.tasks.python import BaseOptions
    from mediapipe.tasks.python.vision import (
        HandLandmarker, HandLandmarkerOptions, HandLandmarksConnections,
        RunningMode, drawing_utils as mp_drawing_utils
    )
    MEDIAPIPE_MODE = "tasks"
    print(f"[VideoAnnotator] Using MediaPipe Tasks API v{mp.__version__}")
except (ImportError, AttributeError):
    try:
        # Fallback to legacy Solutions API (MediaPipe < 0.10)
        import mediapipe as mp
        mp_hands_module = mp.solutions.hands
        mp_drawing_module = mp.solutions.drawing_utils
        mp_drawing_styles_module = mp.solutions.drawing_styles
        MEDIAPIPE_MODE = "solutions"
        print(f"[VideoAnnotator] Using MediaPipe Solutions API v{mp.__version__}")
    except (ImportError, AttributeError):
        print("[VideoAnnotator] MediaPipe not available - hand skeleton disabled")

import config
from gsd_matcher import AnalyzedMovement


@dataclass
class AnnotationSettings:
    """Settings for video annotation"""
    # Colors (BGR format)
    color_efficient: Tuple[int, int, int] = (0, 255, 0)      # Green
    color_inefficient: Tuple[int, int, int] = (0, 0, 255)    # Red
    color_warning: Tuple[int, int, int] = (0, 165, 255)      # Orange
    color_text: Tuple[int, int, int] = (255, 255, 255)       # White
    color_text_bg: Tuple[int, int, int] = (0, 0, 0)          # Black
    color_skeleton_default: Tuple[int, int, int] = (0, 255, 0)  # Green (no active movement)

    # Slow motion settings
    slowdown_factor: float = 0.3  # 30% speed for inefficient movements
    inefficiency_threshold: float = 1.5  # 150% of GSD time = inefficient

    # Display settings
    font_scale: float = 0.7
    line_thickness: int = 2
    annotation_height: int = 120  # Height of annotation bar at bottom


class VideoAnnotator:
    """Creates annotated videos with GSD analysis overlay"""

    def __init__(self, settings: AnnotationSettings = None):
        self.settings = settings or AnnotationSettings()
        self.mediapipe_mode = MEDIAPIPE_MODE
        self.hands = None

        if MEDIAPIPE_MODE == "tasks":
            try:
                # New Tasks API - needs model file
                model_path = os.path.join(os.path.dirname(__file__), "hand_landmarker.task")
                if not os.path.exists(model_path):
                    print(f"[VideoAnnotator] Model file not found: {model_path}")
                    self.mediapipe_mode = None
                else:
                    options = HandLandmarkerOptions(
                        base_options=BaseOptions(model_asset_path=model_path),
                        running_mode=RunningMode.IMAGE,
                        num_hands=2,
                        min_hand_detection_confidence=0.3,
                        min_hand_presence_confidence=0.3,
                        min_tracking_confidence=0.3,
                    )
                    self.hands = HandLandmarker.create_from_options(options)
                    print("[VideoAnnotator] HandLandmarker (Tasks API) initialized OK")
            except Exception as e:
                print(f"[VideoAnnotator] WARNING: Could not init Tasks API: {e}")
                self.mediapipe_mode = None

        elif MEDIAPIPE_MODE == "solutions":
            try:
                self.hands = mp_hands_module.Hands(
                    static_image_mode=True,
                    max_num_hands=2,
                    min_detection_confidence=0.3,
                    min_tracking_confidence=0.3,
                )
                print("[VideoAnnotator] Hands (Solutions API) initialized OK")
            except Exception as e:
                print(f"[VideoAnnotator] WARNING: Could not init Solutions API: {e}")
                self.mediapipe_mode = None
        else:
            print("[VideoAnnotator] No MediaPipe available - skeleton disabled")

    def create_annotated_video(
        self,
        video_path: str,
        movements: List[AnalyzedMovement],
        output_path: str = None,
        show_skeleton: bool = True,
        show_annotations: bool = True,
        apply_slowdown: bool = True
    ) -> str:
        """
        Create an annotated video with GSD analysis overlay

        Args:
            video_path: Path to input video
            movements: List of analyzed movements with GSD codes
            output_path: Path for output video (auto-generated if None)
            show_skeleton: Draw hand skeleton on video
            show_annotations: Show GSD code and time annotations
            apply_slowdown: Slow down inefficient movements

        Returns:
            Path to annotated video file
        """
        # Open input video
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            raise ValueError(f"Could not open video: {video_path}")

        # Get video properties
        fps = cap.get(cv2.CAP_PROP_FPS)
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

        # Calculate new dimensions (add annotation bar)
        new_height = height + self.settings.annotation_height

        # Generate output path if not provided
        if output_path is None:
            temp_file = tempfile.NamedTemporaryFile(
                delete=False,
                suffix="_annotated.mp4"
            )
            output_path = temp_file.name
            temp_file.close()

        # Initialize video writer
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(output_path, fourcc, fps, (width, new_height))

        # Pre-calculate movement timing info
        movement_lookup = self._create_movement_lookup(movements, fps)

        # Process each frame
        frame_num = 0
        while True:
            ret, frame = cap.read()
            if not ret:
                break

            current_time = frame_num / fps

            # Find current movement
            current_movement = self._get_movement_at_time(
                movements, current_time
            )

            # Check if movement is inefficient
            is_inefficient = False
            efficiency_ratio = 1.0
            if current_movement and current_movement.assigned_tmu > 0:
                gsd_time = current_movement.assigned_tmu * config.TMU_TO_SECONDS
                actual_time = current_movement.duration
                efficiency_ratio = actual_time / gsd_time if gsd_time > 0 else 1.0
                is_inefficient = efficiency_ratio > self.settings.inefficiency_threshold

            # Draw hand skeleton with efficiency-based color
            if show_skeleton:
                skeleton_color = self._get_skeleton_color(efficiency_ratio)
                frame = self._draw_hand_skeleton(frame, skeleton_color)

            # Add annotation bar
            if show_annotations:
                frame = self._add_annotation_bar(
                    frame,
                    current_movement,
                    current_time,
                    efficiency_ratio,
                    is_inefficient
                )
            else:
                # Just add black bar for consistent size
                annotation_bar = np.zeros(
                    (self.settings.annotation_height, width, 3),
                    dtype=np.uint8
                )
                frame = np.vstack([frame, annotation_bar])

            # Add efficiency highlight border
            if is_inefficient and show_annotations:
                frame = self._add_inefficiency_border(frame)

            # Write frame (multiple times for slowdown effect)
            if apply_slowdown and is_inefficient:
                # Write frame multiple times to create slowdown effect
                repeat_count = int(1 / self.settings.slowdown_factor)
                for _ in range(repeat_count):
                    out.write(frame)
            else:
                out.write(frame)

            frame_num += 1

        # Cleanup
        cap.release()
        out.release()

        # Re-encode to H.264 for browser compatibility
        # OpenCV's mp4v codec is MPEG-4 Part 2 which browsers can't play
        output_path = self._reencode_to_h264(output_path)

        return output_path

    def _reencode_to_h264(self, video_path: str) -> str:
        """Re-encode video to H.264 using ffmpeg for browser playback"""
        h264_path = video_path.replace(".mp4", "_h264.mp4")
        try:
            result = subprocess.run(
                [
                    "ffmpeg", "-y",
                    "-i", video_path,
                    "-c:v", "libx264",
                    "-preset", "fast",
                    "-crf", "23",
                    "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart",
                    h264_path,
                ],
                capture_output=True, text=True, timeout=300,
            )
            if result.returncode == 0 and os.path.exists(h264_path):
                os.unlink(video_path)  # Remove original mp4v file
                print(f"[VideoAnnotator] Re-encoded to H.264: {h264_path}")
                return h264_path
            else:
                print(f"[VideoAnnotator] ffmpeg failed: {result.stderr[-500:]}")
                return video_path  # Fall back to original
        except FileNotFoundError:
            print("[VideoAnnotator] ffmpeg not found - video may not play in browser")
            return video_path
        except Exception as e:
            print(f"[VideoAnnotator] Re-encode error: {e}")
            return video_path

    def _create_movement_lookup(
        self,
        movements: List[AnalyzedMovement],
        fps: float
    ) -> Dict:
        """Create lookup dictionary for movements by frame range"""
        lookup = {}
        for m in movements:
            start_frame = int(m.start_time * fps)
            end_frame = int(m.end_time * fps)
            for f in range(start_frame, end_frame + 1):
                lookup[f] = m
        return lookup

    def _get_movement_at_time(
        self,
        movements: List[AnalyzedMovement],
        time: float
    ) -> Optional[AnalyzedMovement]:
        """Get the movement that is active at a given time"""
        for m in movements:
            if m.start_time <= time <= m.end_time:
                return m
        return None

    def _get_skeleton_color(self, efficiency_ratio: float) -> Tuple[int, int, int]:
        """Get skeleton color based on movement efficiency ratio"""
        if efficiency_ratio > self.settings.inefficiency_threshold:
            return self.settings.color_inefficient   # Red - inefficient (>150%)
        elif efficiency_ratio > 1.0:
            return self.settings.color_warning        # Orange - slow (100-150%)
        else:
            return self.settings.color_efficient      # Green - efficient (<=100%)

    def _draw_hand_skeleton(self, frame: np.ndarray, color: Tuple[int, int, int] = None) -> np.ndarray:
        """Draw MediaPipe hand skeleton on frame with efficiency-based color"""
        if self.mediapipe_mode is None or self.hands is None:
            return frame

        color = color or self.settings.color_skeleton_default

        try:
            if self.mediapipe_mode == "tasks":
                return self._draw_hand_skeleton_tasks(frame, color)
            else:
                return self._draw_hand_skeleton_solutions(frame, color)
        except Exception as e:
            print(f"[VideoAnnotator] Hand skeleton error: {e}")
            return frame

    def _draw_hand_skeleton_tasks(self, frame: np.ndarray, color: Tuple[int, int, int]) -> np.ndarray:
        """Draw hand skeleton using Tasks API (MediaPipe 0.10.x+)"""
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
        result = self.hands.detect(mp_image)

        if result.hand_landmarks and result.handedness:
            for hand_landmarks, handedness_list in zip(
                result.hand_landmarks, result.handedness
            ):
                hand_label = handedness_list[0].category_name

                # Draw landmarks and connections using Tasks drawing_utils
                mp_drawing_utils.draw_landmarks(
                    frame,
                    hand_landmarks,
                    HandLandmarksConnections.HAND_CONNECTIONS,
                    mp_drawing_utils.DrawingSpec(
                        color=color, thickness=3, circle_radius=3
                    ),
                    mp_drawing_utils.DrawingSpec(
                        color=color, thickness=2, circle_radius=1
                    ),
                )

                # Add hand label near wrist
                h, w = frame.shape[:2]
                wrist = hand_landmarks[0]
                x = int(wrist.x * w)
                y = int(wrist.y * h) - 20
                y = max(20, y)
                cv2.putText(
                    frame, hand_label, (x, y),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2
                )

        return frame

    def _draw_hand_skeleton_solutions(self, frame: np.ndarray, color: Tuple[int, int, int]) -> np.ndarray:
        """Draw hand skeleton using legacy Solutions API (MediaPipe < 0.10)"""
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = self.hands.process(rgb_frame)

        if results.multi_hand_landmarks and results.multi_handedness:
            for hand_landmarks, handedness in zip(
                results.multi_hand_landmarks, results.multi_handedness
            ):
                hand_label = handedness.classification[0].label

                mp_drawing_module.draw_landmarks(
                    frame, hand_landmarks, mp_hands_module.HAND_CONNECTIONS,
                    mp_drawing_module.DrawingSpec(color=color, thickness=3, circle_radius=3),
                    mp_drawing_module.DrawingSpec(color=color, thickness=2, circle_radius=1),
                )

                h, w = frame.shape[:2]
                x = int(hand_landmarks.landmark[0].x * w)
                y = int(hand_landmarks.landmark[0].y * h) - 20
                y = max(20, y)
                cv2.putText(frame, hand_label, (x, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

        return frame

    def _add_annotation_bar(
        self,
        frame: np.ndarray,
        movement: Optional[AnalyzedMovement],
        current_time: float,
        efficiency_ratio: float,
        is_inefficient: bool
    ) -> np.ndarray:
        """Add annotation bar at bottom of frame"""
        height, width = frame.shape[:2]
        bar_height = self.settings.annotation_height

        # Create annotation bar
        bar = np.zeros((bar_height, width, 3), dtype=np.uint8)
        bar[:] = self.settings.color_text_bg

        if movement:
            # Choose color based on efficiency
            if is_inefficient:
                status_color = self.settings.color_inefficient
                status_text = "INEFFICIENT"
            elif efficiency_ratio > 1.0:
                status_color = self.settings.color_warning
                status_text = "SLOW"
            else:
                status_color = self.settings.color_efficient
                status_text = "EFFICIENT"

            # Draw status indicator
            cv2.rectangle(bar, (5, 5), (15, bar_height - 5), status_color, -1)

            # Line 1: GSD Code and Status
            code_text = f"GSD: {movement.assigned_code or 'UNASSIGNED'}"
            cv2.putText(
                bar, code_text, (25, 25),
                cv2.FONT_HERSHEY_SIMPLEX,
                self.settings.font_scale,
                self.settings.color_text,
                self.settings.line_thickness
            )

            # Status badge
            cv2.putText(
                bar, status_text, (width - 150, 25),
                cv2.FONT_HERSHEY_SIMPLEX,
                self.settings.font_scale,
                status_color,
                self.settings.line_thickness
            )

            # Line 2: Description
            desc = movement.movement_description[:60] + "..." if len(movement.movement_description) > 60 else movement.movement_description
            cv2.putText(
                bar, desc, (25, 55),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (200, 200, 200),
                1
            )

            # Line 3: Time comparison
            if movement.assigned_tmu > 0:
                gsd_time = movement.assigned_tmu * config.TMU_TO_SECONDS
                actual_time = movement.duration
                time_text = f"Actual: {actual_time:.2f}s | GSD: {gsd_time:.2f}s | Ratio: {efficiency_ratio:.1%}"

                # Color code the time comparison
                time_color = status_color
                cv2.putText(
                    bar, time_text, (25, 85),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    time_color,
                    1
                )

                # Progress bar showing efficiency
                bar_start_x = 25
                bar_end_x = width - 200
                bar_width = bar_end_x - bar_start_x

                # Background bar
                cv2.rectangle(
                    bar,
                    (bar_start_x, 95),
                    (bar_end_x, 110),
                    (50, 50, 50),
                    -1
                )

                # Filled portion (capped at 200%)
                fill_ratio = min(efficiency_ratio, 2.0) / 2.0
                fill_width = int(bar_width * fill_ratio)
                cv2.rectangle(
                    bar,
                    (bar_start_x, 95),
                    (bar_start_x + fill_width, 110),
                    status_color,
                    -1
                )

                # 100% marker
                marker_x = bar_start_x + int(bar_width * 0.5)
                cv2.line(bar, (marker_x, 93), (marker_x, 112), (255, 255, 255), 2)

            # TMU value
            tmu_text = f"TMU: {movement.assigned_tmu:.0f}"
            cv2.putText(
                bar, tmu_text, (width - 100, 85),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                self.settings.color_text,
                1
            )
        else:
            # No active movement
            cv2.putText(
                bar, f"Time: {current_time:.2f}s - No active movement", (25, 50),
                cv2.FONT_HERSHEY_SIMPLEX,
                self.settings.font_scale,
                (128, 128, 128),
                self.settings.line_thickness
            )

        # Combine frame and annotation bar
        return np.vstack([frame, bar])

    def _add_inefficiency_border(self, frame: np.ndarray) -> np.ndarray:
        """Add red border to indicate inefficient movement"""
        border_size = 5
        frame[:border_size, :] = self.settings.color_inefficient
        frame[-self.settings.annotation_height - border_size:-self.settings.annotation_height, :] = self.settings.color_inefficient
        frame[:, :border_size] = self.settings.color_inefficient
        frame[:, -border_size:] = self.settings.color_inefficient
        return frame

    def close(self):
        """Release resources"""
        if self.hands is not None:
            try:
                if self.mediapipe_mode == "solutions":
                    self.hands.close()
                # Tasks API HandLandmarker doesn't need explicit close
            except:
                pass

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()


def create_annotated_video(
    video_path: str,
    movements: List[AnalyzedMovement],
    output_path: str = None,
    show_skeleton: bool = True,
    show_annotations: bool = True,
    apply_slowdown: bool = True
) -> str:
    """
    Convenience function to create annotated video

    Args:
        video_path: Path to input video
        movements: List of analyzed movements
        output_path: Optional output path
        show_skeleton: Show hand skeleton overlay
        show_annotations: Show GSD code annotations
        apply_slowdown: Slow down inefficient movements

    Returns:
        Path to annotated video
    """
    with VideoAnnotator() as annotator:
        return annotator.create_annotated_video(
            video_path,
            movements,
            output_path,
            show_skeleton,
            show_annotations,
            apply_slowdown
        )


def get_movement_efficiency_summary(
    movements: List[AnalyzedMovement]
) -> Dict:
    """
    Calculate efficiency summary for all movements

    Returns:
        Dictionary with efficiency statistics
    """
    total_movements = len(movements)
    efficient_count = 0
    slow_count = 0
    inefficient_count = 0
    total_time_saved = 0.0
    total_time_lost = 0.0

    inefficient_movements = []

    for m in movements:
        if m.assigned_tmu > 0:
            gsd_time = m.assigned_tmu * config.TMU_TO_SECONDS
            actual_time = m.duration
            efficiency_ratio = actual_time / gsd_time if gsd_time > 0 else 1.0
            time_diff = actual_time - gsd_time

            if efficiency_ratio <= 1.0:
                efficient_count += 1
                total_time_saved += abs(time_diff)
            elif efficiency_ratio <= 1.5:
                slow_count += 1
                total_time_lost += time_diff
            else:
                inefficient_count += 1
                total_time_lost += time_diff
                inefficient_movements.append({
                    'segment_id': m.segment_id,
                    'code': m.assigned_code,
                    'description': m.movement_description,
                    'actual_time': actual_time,
                    'gsd_time': gsd_time,
                    'ratio': efficiency_ratio,
                    'time_lost': time_diff
                })

    return {
        'total_movements': total_movements,
        'efficient_count': efficient_count,
        'slow_count': slow_count,
        'inefficient_count': inefficient_count,
        'efficiency_percentage': (efficient_count / total_movements * 100) if total_movements > 0 else 0,
        'total_time_saved': total_time_saved,
        'total_time_lost': total_time_lost,
        'inefficient_movements': inefficient_movements
    }
