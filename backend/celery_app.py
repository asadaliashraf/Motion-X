"""
Celery application — offloads heavy video/AI processing from the web server.

Usage:
  Start worker:  celery -A celery_app worker --loglevel=info --concurrency=2
  The FastAPI web tier enqueues tasks and polls DB for results.
"""
import os
import sys

_backend_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _backend_dir)

from celery import Celery
import config

celery = Celery(
    "motionx",
    broker=config.REDIS_URL,
    backend=config.REDIS_URL,
)

celery.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    task_track_started=True,
    worker_prefetch_multiplier=1,       # process one task at a time per worker
    task_acks_late=True,                # ack only after task completes
)


@celery.task(bind=True, name="tasks.run_segment_analysis", max_retries=2)
def run_segment_analysis_task(self, session_id: str, api_key: str):
    """
    Heavy video analysis task — runs inside the Celery worker process,
    not inside the FastAPI web process. Updates DB after each movement.
    """
    import asyncio
    import logging
    from services.session_manager import SessionManager
    from services.analysis_service import AnalysisService

    logger = logging.getLogger(__name__)
    logger.info("celery task started session=%s", session_id)

    sm = SessionManager()
    svc = AnalysisService(sm)

    # Restore session from DB into worker memory
    from services.db_service import get_session_detail
    detail = get_session_detail(session_id)
    if not detail:
        logger.error("session not found in DB: %s", session_id)
        return {"error": "session not found"}

    session = sm.create_session()
    session.id = session_id
    session.video_path = detail["video_path"]
    session.segments = detail["segments"]
    session.user_id = None  # worker doesn't need auth context

    try:
        asyncio.run(svc.run_analysis(session))
        logger.info("celery task complete session=%s movements=%d", session_id, len(session.movements))
        return {"status": "complete", "movements": len(session.movements)}
    except Exception as exc:
        logger.exception("celery task failed session=%s", session_id)
        raise self.retry(exc=exc, countdown=10)
