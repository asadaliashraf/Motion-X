"""
In-memory session manager - replaces Streamlit's st.session_state
"""
import uuid
import os
import threading
from typing import Dict, Optional
from datetime import datetime, timedelta


class AnalysisSession:
    """Holds all state for one analysis session"""

    def __init__(self):
        self.id: str = str(uuid.uuid4())
        self.created_at: datetime = datetime.now()
        self.user_id: Optional[int] = None

        # Video state
        self.video_path: Optional[str] = None
        self.video_metadata: Optional[dict] = None

        # Analysis state
        self.segments: list = []
        self.movements: list = []  # List of AnalyzedMovement objects
        self.analysis_complete: bool = False

        # Generated outputs
        self.annotated_video_path: Optional[str] = None
        self.pdf_report_path: Optional[str] = None

        # Settings (hardcoded - all features always enabled, no auto-accept)
        self.settings: dict = {
            "confidence_threshold": 1.01,
            "frame_sample_rate": 1,
            "use_hand_tracking": True,
            "detect_multi_movements": True,
            "use_learning": True,
            "analysis_mode": "video_clips"
        }

        # Task progress tracking
        self.task_status: str = "idle"  # idle, running, complete, error
        self.task_progress: float = 0.0
        self.task_current: int = 0
        self.task_total: int = 0
        self.task_message: str = ""


class SessionManager:
    """Thread-safe in-memory session store"""

    def __init__(self, max_age_hours: int = 4):
        self._sessions: Dict[str, AnalysisSession] = {}
        self._lock = threading.Lock()
        self.max_age = timedelta(hours=max_age_hours)

    def create_session(self) -> AnalysisSession:
        session = AnalysisSession()
        with self._lock:
            self._sessions[session.id] = session
            self._cleanup_expired()
        return session

    def get_session(self, session_id: str) -> Optional[AnalysisSession]:
        with self._lock:
            return self._sessions.get(session_id)

    def delete_session(self, session_id: str):
        with self._lock:
            session = self._sessions.pop(session_id, None)
            if session:
                self._cleanup_session_files(session)

    def _cleanup_expired(self):
        now = datetime.now()
        expired = [
            k for k, v in self._sessions.items()
            if now - v.created_at > self.max_age
        ]
        for k in expired:
            session = self._sessions.pop(k)
            self._cleanup_session_files(session)

    def _cleanup_session_files(self, session: AnalysisSession):
        """Remove temporary files associated with a session"""
        for path in [session.video_path, session.annotated_video_path, session.pdf_report_path]:
            if path and os.path.exists(path):
                try:
                    os.unlink(path)
                except OSError:
                    pass
