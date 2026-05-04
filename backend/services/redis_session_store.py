"""
Redis-backed session store — drop-in companion to SessionManager.

When REDIS_URL is set, active session IDs are mirrored to Redis so that
multiple web workers (uvicorn --workers N) share session state instead of
each keeping their own in-memory dict.

The in-memory SessionManager is still used for the full session object;
Redis stores only the mapping of session_id → user_id so any worker can
validate ownership and route requests correctly.
"""
import json
import logging
from typing import Optional

logger = logging.getLogger(__name__)

try:
    import redis as _redis
    _redis_available = True
except ImportError:
    _redis_available = False


class RedisSessionIndex:
    """Thin Redis index: session_id → user_id, with TTL matching session max age."""

    def __init__(self, redis_url: str, ttl_hours: int = 4):
        self._ttl = ttl_hours * 3600
        self._client = None
        if _redis_available and redis_url:
            try:
                self._client = _redis.from_url(redis_url, decode_responses=True)
                self._client.ping()
                logger.info("Redis session index connected: %s", redis_url)
            except Exception as e:
                logger.warning("Redis unavailable, falling back to in-memory only: %s", e)
                self._client = None

    def set(self, session_id: str, user_id: Optional[int]) -> None:
        if self._client:
            try:
                self._client.setex(f"session:{session_id}", self._ttl, json.dumps(user_id))
            except Exception as e:
                logger.warning("redis set failed: %s", e)

    def get_user_id(self, session_id: str) -> Optional[int]:
        if not self._client:
            return None
        try:
            val = self._client.get(f"session:{session_id}")
            return json.loads(val) if val is not None else None
        except Exception as e:
            logger.warning("redis get failed: %s", e)
            return None

    def delete(self, session_id: str) -> None:
        if self._client:
            try:
                self._client.delete(f"session:{session_id}")
            except Exception as e:
                logger.warning("redis delete failed: %s", e)

    @property
    def available(self) -> bool:
        return self._client is not None
