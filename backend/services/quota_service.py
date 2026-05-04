"""
Per-user daily AI API call quota — prevents Financial DoS via unbounded Gemini/Groq usage.

Usage:
    from services.quota_service import check_and_increment_quota

    # Call before each AI API request. Raises HTTPException(429) if over quota.
    check_and_increment_quota(user_id)
"""
import logging
from datetime import date
from fastapi import HTTPException

import config
from database import SessionLocal
from models.db_models import ApiUsageModel

logger = logging.getLogger(__name__)


def check_and_increment_quota(user_id: int) -> int:
    """
    Increment today's call count for this user and return the new count.
    Raises HTTP 429 if the daily quota would be exceeded.
    Returns 0 if quota enforcement is disabled (API_DAILY_QUOTA == 0).
    """
    if config.API_DAILY_QUOTA <= 0:
        return 0

    today = date.today().isoformat()
    db = SessionLocal()
    try:
        row = (
            db.query(ApiUsageModel)
            .filter(ApiUsageModel.user_id == user_id, ApiUsageModel.date == today)
            .first()
        )
        if row is None:
            row = ApiUsageModel(user_id=user_id, date=today, call_count=0)
            db.add(row)

        if row.call_count >= config.API_DAILY_QUOTA:
            logger.warning("quota_exceeded user_id=%s date=%s count=%s limit=%s",
                           user_id, today, row.call_count, config.API_DAILY_QUOTA)
            raise HTTPException(
                status_code=429,
                detail=f"Daily AI analysis quota of {config.API_DAILY_QUOTA} calls exceeded. "
                       "Quota resets at midnight."
            )

        row.call_count += 1
        from datetime import datetime
        row.updated_at = datetime.utcnow()
        db.commit()
        return row.call_count
    except HTTPException:
        raise
    except Exception:
        db.rollback()
        logger.exception("quota check failed for user_id=%s — allowing request", user_id)
        return 0
    finally:
        db.close()


def get_usage_today(user_id: int) -> dict:
    """Return today's usage stats for a user."""
    today = date.today().isoformat()
    db = SessionLocal()
    try:
        row = (
            db.query(ApiUsageModel)
            .filter(ApiUsageModel.user_id == user_id, ApiUsageModel.date == today)
            .first()
        )
        used = row.call_count if row else 0
        limit = config.API_DAILY_QUOTA
        return {
            "date": today,
            "calls_used": used,
            "calls_limit": limit,
            "calls_remaining": max(0, limit - used) if limit > 0 else -1,
            "quota_enabled": limit > 0,
        }
    finally:
        db.close()
