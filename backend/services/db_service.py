"""
Database CRUD operations for persisting analysis data.
Write-through cache: in-memory SessionManager stays primary for active sessions,
DB is written at checkpoints for persistence.
"""
import json
from typing import List, Optional
from datetime import datetime
from sqlalchemy.orm import Session as DBSession

from database import SessionLocal
from models.db_models import SessionModel, SegmentModel, MovementModel, LearningCorrectionModel


# ─── Session CRUD ────────────────────────────────────────────────────────────

def create_session_record(session_id: str, user_id: int = None) -> SessionModel:
    db = SessionLocal()
    try:
        row = SessionModel(id=session_id, user_id=user_id)
        db.add(row)
        db.commit()
        db.refresh(row)
        return row
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def update_session_video(session_id: str, video_filename: str, video_path: str, metadata: dict):
    db = SessionLocal()
    try:
        row = db.query(SessionModel).filter(SessionModel.id == session_id).first()
        if not row:
            return
        row.video_filename = video_filename
        row.video_path = video_path
        row.fps = metadata.get("fps")
        row.frame_count = metadata.get("frame_count")
        row.duration_seconds = metadata.get("duration_seconds")
        row.width = metadata.get("width")
        row.height = metadata.get("height")
        row.resolution = metadata.get("resolution")
        row.updated_at = datetime.utcnow()
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def update_session_complete(session_id: str, complete: bool = True):
    db = SessionLocal()
    try:
        row = db.query(SessionModel).filter(SessionModel.id == session_id).first()
        if row:
            row.analysis_complete = complete
            row.updated_at = datetime.utcnow()
            db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def update_session_annotated_path(session_id: str, annotated_video_path: str):
    db = SessionLocal()
    try:
        row = db.query(SessionModel).filter(SessionModel.id == session_id).first()
        if row:
            row.annotated_video_path = annotated_video_path
            row.updated_at = datetime.utcnow()
            db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def update_session_settings(session_id: str, settings: dict):
    db = SessionLocal()
    try:
        row = db.query(SessionModel).filter(SessionModel.id == session_id).first()
        if row:
            row.settings_json = json.dumps(settings)
            row.updated_at = datetime.utcnow()
            db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def get_session_owner(session_id: str) -> Optional[int]:
    """Return the user_id that owns this session, or None if not found."""
    db = SessionLocal()
    try:
        row = db.query(SessionModel.user_id).filter(SessionModel.id == session_id).first()
        return row[0] if row else None
    finally:
        db.close()


# ─── Segments CRUD ───────────────────────────────────────────────────────────

def save_segments(session_id: str, segments: list):
    db = SessionLocal()
    try:
        db.query(SegmentModel).filter(SegmentModel.session_id == session_id).delete()
        for seg in segments:
            d = seg.to_dict() if hasattr(seg, "to_dict") else seg
            row = SegmentModel(
                session_id=session_id,
                segment_id=d["segment_id"],
                start_frame=d["start_frame"],
                end_frame=d["end_frame"],
                start_time=d["start_time"],
                end_time=d["end_time"],
                duration=d["duration"],
                motion_intensity=d["motion_intensity"],
                key_frame=d["key_frame"],
            )
            db.add(row)
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


# ─── Movements CRUD ──────────────────────────────────────────────────────────

def save_movements(session_id: str, movements: list):
    """Bulk upsert analyzed movements (delete-then-insert within a transaction)."""
    db = SessionLocal()
    try:
        db.query(MovementModel).filter(MovementModel.session_id == session_id).delete()
        for m in movements:
            d = m.to_dict() if hasattr(m, "to_dict") else m
            row = MovementModel(
                session_id=session_id,
                segment_id=d["segment_id"],
                start_time=d["start_time"],
                end_time=d["end_time"],
                duration=d["duration"],
                movement_description=d.get("movement_description", ""),
                hand_usage=d.get("hand_usage", ""),
                ai_suggestions_json=json.dumps(d.get("ai_suggestions", [])),
                assigned_code=d.get("assigned_code"),
                assigned_tmu=d.get("assigned_tmu", 0.0),
                confidence=d.get("confidence", 0.0),
                status=d.get("status", "pending"),
                notes=d.get("notes", ""),
            )
            db.add(row)
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def save_single_movement(session_id: str, movement) -> None:
    """Persist a single movement (checkpoint after each AI analysis)."""
    db = SessionLocal()
    try:
        d = movement.to_dict() if hasattr(movement, "to_dict") else movement
        existing = (
            db.query(MovementModel)
            .filter(MovementModel.session_id == session_id, MovementModel.segment_id == d["segment_id"])
            .first()
        )
        if existing:
            existing.movement_description = d.get("movement_description", "")
            existing.hand_usage = d.get("hand_usage", "")
            existing.ai_suggestions_json = json.dumps(d.get("ai_suggestions", []))
            existing.assigned_code = d.get("assigned_code")
            existing.assigned_tmu = d.get("assigned_tmu", 0.0)
            existing.confidence = d.get("confidence", 0.0)
            existing.status = d.get("status", "pending")
            existing.notes = d.get("notes", "")
            existing.updated_at = datetime.utcnow()
        else:
            row = MovementModel(
                session_id=session_id,
                segment_id=d["segment_id"],
                start_time=d["start_time"],
                end_time=d["end_time"],
                duration=d["duration"],
                movement_description=d.get("movement_description", ""),
                hand_usage=d.get("hand_usage", ""),
                ai_suggestions_json=json.dumps(d.get("ai_suggestions", [])),
                assigned_code=d.get("assigned_code"),
                assigned_tmu=d.get("assigned_tmu", 0.0),
                confidence=d.get("confidence", 0.0),
                status=d.get("status", "pending"),
                notes=d.get("notes", ""),
            )
            db.add(row)
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def update_movement(session_id: str, segment_id: int, code: str, tmu: float, status: str):
    db = SessionLocal()
    try:
        row = (
            db.query(MovementModel)
            .filter(MovementModel.session_id == session_id, MovementModel.segment_id == segment_id)
            .first()
        )
        if row:
            row.assigned_code = code
            row.assigned_tmu = tmu
            row.status = status
            row.updated_at = datetime.utcnow()
            db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


# ─── Conversion: DB row → AnalyzedMovement dataclass ─────────────────────────

def movement_model_to_dataclass(row: MovementModel):
    from core.gsd_matcher import AnalyzedMovement, ReviewStatus

    suggestions = []
    if row.ai_suggestions_json:
        try:
            suggestions = json.loads(row.ai_suggestions_json)
        except (json.JSONDecodeError, TypeError):
            suggestions = []

    return AnalyzedMovement(
        segment_id=row.segment_id,
        start_time=row.start_time,
        end_time=row.end_time,
        duration=row.duration,
        movement_description=row.movement_description or "",
        hand_usage=row.hand_usage or "",
        ai_suggestions=suggestions,
        assigned_code=row.assigned_code,
        assigned_tmu=row.assigned_tmu or 0.0,
        confidence=row.confidence or 0.0,
        status=ReviewStatus(row.status) if row.status else ReviewStatus.PENDING,
        notes=row.notes or "",
    )


def segment_model_to_dataclass(row: SegmentModel):
    from core.motion_detector import MotionSegment

    return MotionSegment(
        segment_id=row.segment_id,
        start_frame=row.start_frame,
        end_frame=row.end_frame,
        start_time=row.start_time,
        end_time=row.end_time,
        duration=row.duration,
        motion_intensity=row.motion_intensity,
        key_frame=row.key_frame,
    )


# ─── Learning Corrections CRUD ───────────────────────────────────────────────

def save_learning_correction(
    ai_suggested_code: str,
    ai_confidence: float,
    correct_code: str,
    movement_description: str,
    hand_usage: str,
    duration: float,
    video_name: str,
    feature_hash: str,
):
    db = SessionLocal()
    try:
        row = LearningCorrectionModel(
            ai_suggested_code=ai_suggested_code,
            ai_confidence=ai_confidence,
            correct_code=correct_code,
            movement_description=movement_description,
            hand_usage=hand_usage,
            duration=duration,
            video_name=video_name,
            feature_hash=feature_hash,
        )
        db.add(row)
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def get_all_corrections() -> list:
    db = SessionLocal()
    try:
        rows = db.query(LearningCorrectionModel).all()
        return [
            {
                "ai_suggested_code": r.ai_suggested_code,
                "ai_confidence": r.ai_confidence,
                "correct_code": r.correct_code,
                "movement_description": r.movement_description,
                "hand_usage": r.hand_usage,
                "duration": r.duration,
                "video_name": r.video_name,
                "feature_hash": r.feature_hash,
                "timestamp": r.created_at.isoformat() if r.created_at else "",
            }
            for r in rows
        ]
    finally:
        db.close()


def clear_all_corrections():
    db = SessionLocal()
    try:
        db.query(LearningCorrectionModel).delete()
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


# ─── History (list / load / delete past sessions) ────────────────────────────

def list_sessions(user_id: int = None) -> list:
    db = SessionLocal()
    try:
        query = db.query(SessionModel).filter(SessionModel.analysis_complete == True)
        if user_id is not None:
            query = query.filter(SessionModel.user_id == user_id)
        rows = query.order_by(SessionModel.created_at.desc()).all()
        results = []
        for r in rows:
            movement_count = db.query(MovementModel).filter(MovementModel.session_id == r.id).count()
            segment_count = db.query(SegmentModel).filter(SegmentModel.session_id == r.id).count()
            results.append({
                "session_id": r.id,
                "created_at": r.created_at.isoformat() if r.created_at else "",
                "video_filename": r.video_filename,
                "duration_seconds": r.duration_seconds,
                "resolution": r.resolution,
                "segment_count": segment_count,
                "movement_count": movement_count,
            })
        return results
    finally:
        db.close()


def get_session_detail(session_id: str) -> Optional[dict]:
    db = SessionLocal()
    try:
        row = db.query(SessionModel).filter(SessionModel.id == session_id).first()
        if not row:
            return None

        segment_rows = (
            db.query(SegmentModel)
            .filter(SegmentModel.session_id == session_id)
            .order_by(SegmentModel.segment_id)
            .all()
        )
        movement_rows = (
            db.query(MovementModel)
            .filter(MovementModel.session_id == session_id)
            .order_by(MovementModel.segment_id)
            .all()
        )

        segments = [segment_model_to_dataclass(s) for s in segment_rows]
        movements = [movement_model_to_dataclass(m) for m in movement_rows]

        settings = {}
        if row.settings_json:
            try:
                settings = json.loads(row.settings_json)
            except (json.JSONDecodeError, TypeError):
                settings = {}

        return {
            "session_id": row.id,
            "created_at": row.created_at,
            "video_filename": row.video_filename,
            "video_path": row.video_path,
            "fps": row.fps,
            "frame_count": row.frame_count,
            "duration_seconds": row.duration_seconds,
            "width": row.width,
            "height": row.height,
            "resolution": row.resolution,
            "analysis_complete": row.analysis_complete,
            "annotated_video_path": row.annotated_video_path,
            "settings": settings,
            "segments": segments,
            "movements": movements,
        }
    finally:
        db.close()


def delete_session_record(session_id: str) -> bool:
    db = SessionLocal()
    try:
        row = db.query(SessionModel).filter(SessionModel.id == session_id).first()
        if not row:
            return False
        db.delete(row)
        db.commit()
        return True
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
