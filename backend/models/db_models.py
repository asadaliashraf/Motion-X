"""
SQLAlchemy ORM models for MS SQL Server Express.
"""
import uuid
from datetime import datetime
from sqlalchemy import String, Integer, Float, DateTime, Text, Boolean, ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from typing import Optional, List

from database import Base


class UserModel(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), default="analyst")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    sessions: Mapped[List["SessionModel"]] = relationship(back_populates="user", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_users_email", "email"),
        Index("ix_users_role", "role"),
    )


class SessionModel(Base):
    __tablename__ = "sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    video_filename: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    video_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    fps: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    frame_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    duration_seconds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    width: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    height: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    resolution: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    analysis_complete: Mapped[bool] = mapped_column(Boolean, default=False)
    annotated_video_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    settings_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    user: Mapped[Optional["UserModel"]] = relationship(back_populates="sessions")
    segments: Mapped[List["SegmentModel"]] = relationship(back_populates="session", cascade="all, delete-orphan")
    movements: Mapped[List["MovementModel"]] = relationship(back_populates="session", cascade="all, delete-orphan")


class SegmentModel(Base):
    __tablename__ = "segments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(36), ForeignKey("sessions.id", ondelete="CASCADE"))
    segment_id: Mapped[int] = mapped_column(Integer)
    start_frame: Mapped[int] = mapped_column(Integer)
    end_frame: Mapped[int] = mapped_column(Integer)
    start_time: Mapped[float] = mapped_column(Float)
    end_time: Mapped[float] = mapped_column(Float)
    duration: Mapped[float] = mapped_column(Float)
    motion_intensity: Mapped[float] = mapped_column(Float)
    key_frame: Mapped[int] = mapped_column(Integer)

    session: Mapped["SessionModel"] = relationship(back_populates="segments")

    __table_args__ = (
        Index("ix_segments_session_id", "session_id"),
    )


class MovementModel(Base):
    __tablename__ = "movements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(36), ForeignKey("sessions.id", ondelete="CASCADE"))
    segment_id: Mapped[int] = mapped_column(Integer)
    start_time: Mapped[float] = mapped_column(Float)
    end_time: Mapped[float] = mapped_column(Float)
    duration: Mapped[float] = mapped_column(Float)
    movement_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    hand_usage: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    ai_suggestions_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    assigned_code: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    assigned_tmu: Mapped[Optional[float]] = mapped_column(Float, default=0.0)
    confidence: Mapped[Optional[float]] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    session: Mapped["SessionModel"] = relationship(back_populates="movements")

    __table_args__ = (
        Index("ix_movements_session_id", "session_id"),
        Index("ix_movements_status", "status"),
    )


class ApiUsageModel(Base):
    """Tracks daily AI API calls per user to prevent Financial DoS."""
    __tablename__ = "api_usage"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    date: Mapped[str] = mapped_column(String(10), nullable=False)   # YYYY-MM-DD
    call_count: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("ix_api_usage_user_date", "user_id", "date", unique=True),
    )


class RevokedTokenModel(Base):
    __tablename__ = "revoked_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    jti: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    revoked_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    __table_args__ = (
        Index("ix_revoked_tokens_jti", "jti"),
        Index("ix_revoked_tokens_expires", "expires_at"),
    )


class LearningCorrectionModel(Base):
    __tablename__ = "learning_corrections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ai_suggested_code: Mapped[str] = mapped_column(String(50))
    ai_confidence: Mapped[float] = mapped_column(Float)
    correct_code: Mapped[str] = mapped_column(String(50))
    movement_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    hand_usage: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    duration: Mapped[float] = mapped_column(Float)
    video_name: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    feature_hash: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("ix_learning_feature_hash", "feature_hash"),
    )
