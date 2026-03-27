"""
History endpoints - list, load, and delete past analysis sessions from DB.
"""
import asyncio
from fastapi import APIRouter, HTTPException, Depends
from typing import List

from models.schemas import SessionHistoryItem
from services.auth_service import get_current_user, require_role

router = APIRouter()


def get_session_manager():
    from main import session_manager
    return session_manager


@router.get("", response_model=List[SessionHistoryItem])
async def list_history(current_user: dict = Depends(get_current_user)):
    """List completed analysis sessions. Admin sees all, others see own."""
    from services.db_service import list_sessions
    user_filter = None if current_user["role"] == "admin" else current_user["id"]
    rows = await asyncio.to_thread(list_sessions, user_filter)
    return [SessionHistoryItem(**r) for r in rows]


@router.get("/{session_id}")
async def load_history_session(session_id: str, current_user: dict = Depends(get_current_user)):
    """Load a past session from the database into the in-memory session manager."""
    from services.db_service import get_session_detail

    detail = await asyncio.to_thread(get_session_detail, session_id)
    if not detail:
        raise HTTPException(404, "Session not found in database")

    sm = get_session_manager()

    # Check if session already loaded in memory
    existing = sm.get_session(session_id)
    if existing and existing.analysis_complete:
        return {"status": "ok", "session_id": session_id, "message": "Session already loaded"}

    # Create a new in-memory session and populate it
    from services.session_manager import AnalysisSession
    session = AnalysisSession()
    session.id = detail["session_id"]
    session.created_at = detail["created_at"]
    session.video_path = detail.get("video_path")
    session.video_metadata = {
        "fps": detail.get("fps"),
        "frame_count": detail.get("frame_count"),
        "duration_seconds": detail.get("duration_seconds"),
        "width": detail.get("width"),
        "height": detail.get("height"),
        "resolution": detail.get("resolution"),
    }
    session.segments = detail.get("segments", [])
    session.movements = detail.get("movements", [])
    session.analysis_complete = detail.get("analysis_complete", False)
    session.annotated_video_path = detail.get("annotated_video_path")
    if detail.get("settings"):
        session.settings.update(detail["settings"])

    # Register it in the session manager
    with sm._lock:
        sm._sessions[session.id] = session

    return {
        "status": "ok",
        "session_id": session_id,
        "message": "Session restored from database",
        "segments": len(session.segments),
        "movements": len(session.movements),
    }


@router.delete("/{session_id}")
async def delete_history_session(session_id: str, current_user: dict = Depends(require_role(["admin", "analyst"]))):
    """Delete a session from the database (and from memory if loaded)."""
    from services.db_service import delete_session_record

    sm = get_session_manager()
    sm.delete_session(session_id)

    deleted = await asyncio.to_thread(delete_session_record, session_id)
    if not deleted:
        raise HTTPException(404, "Session not found in database")

    return {"status": "ok", "message": "Session deleted"}
