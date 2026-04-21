"""
Settings and learning system endpoints
"""
from fastapi import APIRouter, Header, HTTPException, Depends

from models.schemas import AnalysisSettings, LearningStatsResponse
from services.auth_service import get_current_user, require_role

router = APIRouter()


def get_session_manager():
    from main import session_manager
    return session_manager


@router.get("")
async def get_settings(x_session_id: str = Header(...), current_user: dict = Depends(get_current_user)):
    """Get current session settings"""
    sm = get_session_manager()
    session = sm.get_session(x_session_id)
    if not session:
        raise HTTPException(404, "Session not found")
    return session.settings


@router.put("")
async def update_settings(
    settings: AnalysisSettings,
    x_session_id: str = Header(...),
    current_user: dict = Depends(require_role(["admin", "analyst"]))
):
    """Update session settings"""
    sm = get_session_manager()
    session = sm.get_session(x_session_id)
    if not session:
        raise HTTPException(404, "Session not found")

    session.settings.update(settings.model_dump())
    return {"status": "ok", "settings": session.settings}


@router.get("/learning/stats", response_model=LearningStatsResponse)
async def get_learning_stats(current_user: dict = Depends(get_current_user)):
    """Get learning system statistics"""
    from core.learning_system import get_learning_system
    learning = get_learning_system()
    stats = learning.get_statistics()

    return LearningStatsResponse(
        total_corrections=stats.get('total_corrections', 0),
        unique_videos=stats.get('unique_videos', 0),
        accuracy_improvements={}
    )


@router.delete("/learning/clear")
async def clear_learning_data(current_user: dict = Depends(require_role(["admin", "analyst"]))):
    """Clear all learned corrections"""
    from core.learning_system import get_learning_system
    learning = get_learning_system()
    learning.clear_all()
    return {"status": "ok", "message": "Learning data cleared"}
