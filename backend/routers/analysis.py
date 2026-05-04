"""
Analysis endpoints - motion detection and AI analysis
"""
import asyncio
import logging
from fastapi import APIRouter, Header, HTTPException, BackgroundTasks, Depends

logger = logging.getLogger(__name__)

import config
from models.schemas import (
    DetectionResponse, MotionSegmentResponse,
    AnalysisSettings, AnalysisStatusResponse
)
from services.session_manager import SessionManager
from services.analysis_service import AnalysisService
from services.auth_service import get_current_user, require_role

router = APIRouter()


def get_services():
    from main import session_manager, analysis_service
    return session_manager, analysis_service


@router.post("/detect", response_model=DetectionResponse)
async def detect_movements(x_session_id: str = Header(...), current_user: dict = Depends(require_role(["admin", "analyst"]))):
    """Run motion detection on uploaded video"""
    sm, svc = get_services()
    session = sm.get_session(x_session_id)
    if not session:
        raise HTTPException(404, "Session not found")
    if not session.video_path:
        raise HTTPException(400, "No video uploaded")

    try:
        segments = await svc.run_detection(session)

        return DetectionResponse(
            segments=[
                MotionSegmentResponse(
                    segment_id=s.segment_id,
                    start_frame=s.start_frame,
                    end_frame=s.end_frame,
                    start_time=round(s.start_time, 3),
                    end_time=round(s.end_time, 3),
                    duration=round(s.duration, 3),
                    motion_intensity=round(s.motion_intensity, 4),
                    key_frame=s.key_frame
                )
                for s in segments
            ],
            total_segments=len(segments)
        )
    except Exception as e:
        raise HTTPException(500, f"Detection failed: {str(e)}")


@router.post("/analyze")
async def start_analysis(
    background_tasks: BackgroundTasks,
    x_session_id: str = Header(...),
    current_user: dict = Depends(require_role(["admin", "analyst"]))
):
    """Start AI analysis as a background task"""
    import asyncio
    from services.quota_service import check_and_increment_quota
    await asyncio.to_thread(check_and_increment_quota, current_user["id"])

    sm, svc = get_services()
    session = sm.get_session(x_session_id)
    if not session:
        raise HTTPException(404, "Session not found")
    if not session.segments:
        raise HTTPException(400, "No segments detected. Run detection first.")
    if session.task_status == "running":
        raise HTTPException(409, "Analysis already in progress")

    # Reset state and clear any previous cancellation
    session.cancel_event.clear()
    session.task_status = "running"
    session.task_progress = 0
    session.movements = []
    session.analysis_complete = False

    # Run in background
    async def _run():
        try:
            await svc.run_analysis(session)
        except Exception:
            logger.exception("analyze background task error session=%s", x_session_id)

    background_tasks.add_task(_run)

    return {"status": "started", "total_segments": len(session.segments)}


@router.get("/status", response_model=AnalysisStatusResponse)
async def get_analysis_status(x_session_id: str = Header(...), current_user: dict = Depends(get_current_user)):
    """Poll analysis progress"""
    sm, _ = get_services()
    session = sm.get_session(x_session_id)
    if not session:
        raise HTTPException(404, "Session not found")

    return AnalysisStatusResponse(
        status=session.task_status,
        progress=session.task_progress,
        current_segment=session.task_current,
        total_segments=session.task_total,
        message=session.task_message
    )


@router.post("/full-analyze")
async def start_full_analysis(
    background_tasks: BackgroundTasks,
    x_session_id: str = Header(...),
    current_user: dict = Depends(require_role(["admin", "analyst"]))
):
    """Start full-video GSD analysis as a background task (new pipeline)"""
    import asyncio
    from services.quota_service import check_and_increment_quota
    await asyncio.to_thread(check_and_increment_quota, current_user["id"])

    sm, svc = get_services()
    session = sm.get_session(x_session_id)
    if not session:
        raise HTTPException(404, "Session not found")
    if not session.video_path:
        raise HTTPException(400, "No video uploaded")
    if session.task_status == "running":
        raise HTTPException(409, "Analysis already in progress")

    # Reset state
    session.task_status = "running"
    session.task_progress = 0
    session.task_current = 0
    session.task_total = 1
    session.task_message = "Starting full video analysis..."
    session.movements = []
    session.analysis_complete = False

    # Clear any previous cancellation flag before starting fresh
    session.cancel_event.clear()

    # Run in background
    async def _run():
        try:
            await svc.run_full_analysis(session)
        except Exception as e:
            logger.exception("full-analyze background task error session=%s", x_session_id)

    background_tasks.add_task(_run)

    return {"status": "started", "message": "Full video analysis started"}


@router.get("/quota")
async def get_quota(current_user: dict = Depends(get_current_user)):
    """Return today's AI API usage and remaining quota for the current user."""
    import asyncio
    from services.quota_service import get_usage_today
    return await asyncio.to_thread(get_usage_today, current_user["id"])


@router.post("/cancel")
async def cancel_analysis(
    x_session_id: str = Header(...),
    current_user: dict = Depends(require_role(["admin", "analyst"]))
):
    """Cancel a running analysis for this session."""
    sm, _ = get_services()
    session = sm.get_session(x_session_id)
    if not session:
        raise HTTPException(404, "Session not found")
    if session.task_status != "running":
        return {"status": "ok", "message": "Nothing to cancel"}
    session.cancel_event.set()
    logger.info("analysis cancel requested via API session=%s user=%s", x_session_id, current_user["id"])
    return {"status": "ok", "message": "Cancellation requested"}


@router.put("/settings")
async def update_analysis_settings(
    settings: AnalysisSettings,
    x_session_id: str = Header(...),
    current_user: dict = Depends(require_role(["admin", "analyst"]))
):
    """Update analysis settings for session"""
    sm, _ = get_services()
    session = sm.get_session(x_session_id)
    if not session:
        raise HTTPException(404, "Session not found")

    session.settings.update(settings.model_dump())
    return {"status": "ok", "settings": session.settings}
