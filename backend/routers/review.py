"""
Movement review endpoints - get, confirm, modify movements
"""
from fastapi import APIRouter, Header, HTTPException, Depends
from typing import List

import config
from models.schemas import (
    MovementResponse, AISuggestion, ConfirmMovementRequest,
    ReviewSummaryResponse, CycleTimeResponse
)
from services.auth_service import get_current_user, require_role

router = APIRouter()


def get_session_manager():
    from main import session_manager
    return session_manager


def movement_to_response(m) -> MovementResponse:
    """Convert AnalyzedMovement to API response"""
    suggestions = []
    for s in (m.ai_suggestions or []):
        suggestions.append(AISuggestion(
            code=s.get('code', ''),
            description=s.get('description', ''),
            confidence=s.get('confidence', 0),
            reasoning=s.get('reasoning', ''),
            time_tmu=s.get('time_tmu', 0),
            learned_boost=s.get('learned_boost', False),
            learned_suggestion=s.get('learned_suggestion', False)
        ))

    return MovementResponse(
        segment_id=m.segment_id,
        start_time=m.start_time,
        end_time=m.end_time,
        duration=m.duration,
        movement_description=m.movement_description,
        hand_usage=m.hand_usage,
        ai_suggestions=suggestions,
        assigned_code=m.assigned_code,
        assigned_tmu=m.assigned_tmu,
        confidence=m.confidence,
        status=m.status.value if hasattr(m.status, 'value') else str(m.status),
        notes=m.notes or ""
    )


@router.get("", response_model=List[MovementResponse])
async def get_movements(x_session_id: str = Header(...), current_user: dict = Depends(get_current_user)):
    """Get all analyzed movements"""
    sm = get_session_manager()
    session = sm.get_session(x_session_id)
    if not session:
        raise HTTPException(404, "Session not found")

    return [movement_to_response(m) for m in session.movements]


@router.get("/pending", response_model=List[MovementResponse])
async def get_pending_movements(x_session_id: str = Header(...), current_user: dict = Depends(get_current_user)):
    """Get movements pending review"""
    sm = get_session_manager()
    session = sm.get_session(x_session_id)
    if not session:
        raise HTTPException(404, "Session not found")

    from core.gsd_matcher import ReviewStatus
    pending = [m for m in session.movements if m.status == ReviewStatus.PENDING]
    return [movement_to_response(m) for m in pending]


@router.get("/summary", response_model=ReviewSummaryResponse)
async def get_review_summary(x_session_id: str = Header(...), current_user: dict = Depends(get_current_user)):
    """Get review status summary"""
    sm = get_session_manager()
    session = sm.get_session(x_session_id)
    if not session:
        raise HTTPException(404, "Session not found")

    from core.gsd_matcher import MovementMatcher
    matcher = MovementMatcher()
    summary = matcher.get_review_summary(session.movements)

    return ReviewSummaryResponse(
        auto_accepted=summary.get('auto_accepted', 0),
        pending=summary.get('pending', 0),
        confirmed=summary.get('confirmed', 0),
        modified=summary.get('modified', 0),
        rejected=summary.get('rejected', 0),
        total=len(session.movements)
    )


@router.get("/cycle-time", response_model=CycleTimeResponse)
async def get_cycle_time(x_session_id: str = Header(...), current_user: dict = Depends(get_current_user)):
    """Calculate cycle time from assigned movements"""
    sm = get_session_manager()
    session = sm.get_session(x_session_id)
    if not session:
        raise HTTPException(404, "Session not found")

    from core.gsd_matcher import MovementMatcher
    matcher = MovementMatcher()
    ct = matcher.calculate_cycle_time(session.movements)

    return CycleTimeResponse(
        total_tmu=ct['total_tmu'],
        total_seconds=ct['total_seconds'],
        total_minutes=ct.get('total_minutes', ct['total_seconds'] / 60),
        movements_assigned=ct.get('movements_assigned', 0),
        movements_pending=ct.get('movements_pending', 0),
        total_movements=ct.get('total_movements', len(session.movements)),
        completion_percentage=ct.get('completion_percentage', 0)
    )


@router.put("/{segment_id}/confirm")
async def confirm_movement(
    segment_id: int,
    req: ConfirmMovementRequest,
    x_session_id: str = Header(...),
    current_user: dict = Depends(require_role(["admin", "analyst"]))
):
    """Confirm or modify a movement's GSD code"""
    sm = get_session_manager()
    session = sm.get_session(x_session_id)
    if not session:
        raise HTTPException(404, "Session not found")

    from core.gsd_matcher import MovementMatcher
    from core.learning_system import get_learning_system

    # Find the movement
    movement = None
    idx = None
    for i, m in enumerate(session.movements):
        if m.segment_id == segment_id:
            movement = m
            idx = i
            break

    if movement is None:
        raise HTTPException(404, f"Movement {segment_id} not found")

    # Record correction for learning system if code differs
    use_learning = session.settings.get('use_learning', True)
    if use_learning and movement.ai_suggestions:
        top_suggestion = movement.ai_suggestions[0]
        ai_code = top_suggestion.get('code', '')
        ai_confidence = top_suggestion.get('confidence', 0)

        if req.code != ai_code:
            learning = get_learning_system()
            learning.record_correction(
                ai_suggested_code=ai_code,
                ai_confidence=ai_confidence,
                correct_code=req.code,
                movement_description=movement.movement_description,
                hand_usage=movement.hand_usage,
                duration=movement.duration,
                video_name=session.video_path or 'unknown'
            )

    # Update movement
    matcher = MovementMatcher()
    updated = matcher.assign_code(movement, req.code, confirmed_by_human=req.confirmed_by_human)
    session.movements[idx] = updated

    # Persist movement update to DB (run in thread to avoid blocking event loop)
    import asyncio
    from services.db_service import update_movement as db_update_movement
    try:
        status_val = updated.status.value if hasattr(updated.status, 'value') else str(updated.status)
        await asyncio.to_thread(db_update_movement, x_session_id, segment_id, updated.assigned_code or "", updated.assigned_tmu, status_val)
    except Exception as e:
        print(f"[DB] Warning: could not persist movement update: {e}")

    return movement_to_response(updated)
