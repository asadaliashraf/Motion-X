"""
Pydantic models for API request/response schemas
"""
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from enum import Enum


class ReviewStatusEnum(str, Enum):
    pending = "pending"
    auto_accepted = "auto_accepted"
    confirmed = "confirmed"
    modified = "modified"
    rejected = "rejected"


# --- Session ---
class SessionResponse(BaseModel):
    session_id: str


# --- Video ---
class VideoMetadataResponse(BaseModel):
    fps: float
    frame_count: int
    duration_seconds: float
    width: int
    height: int
    resolution: str


class VideoUploadResponse(BaseModel):
    session_id: str
    metadata: VideoMetadataResponse
    message: str = "Video uploaded successfully"


# --- Motion Segments ---
class MotionSegmentResponse(BaseModel):
    segment_id: int
    start_frame: int
    end_frame: int
    start_time: float
    end_time: float
    duration: float
    motion_intensity: float
    key_frame: int


class DetectionResponse(BaseModel):
    segments: List[MotionSegmentResponse]
    total_segments: int


# --- AI Suggestions ---
class AISuggestion(BaseModel):
    code: str
    description: Optional[str] = ""
    confidence: float = 0.0
    reasoning: Optional[str] = ""
    time_tmu: Optional[float] = 0
    learned_boost: Optional[bool] = False
    learned_suggestion: Optional[bool] = False


# --- Movements ---
class MovementResponse(BaseModel):
    segment_id: int
    start_time: float
    end_time: float
    duration: float
    movement_description: str
    hand_usage: str
    ai_suggestions: List[AISuggestion]
    assigned_code: Optional[str] = None
    assigned_tmu: float = 0
    confidence: float = 0
    status: str
    notes: str = ""


class ConfirmMovementRequest(BaseModel):
    code: str
    confirmed_by_human: bool = True


class ReviewSummaryResponse(BaseModel):
    auto_accepted: int = 0
    pending: int = 0
    confirmed: int = 0
    modified: int = 0
    rejected: int = 0
    total: int = 0


class CycleTimeResponse(BaseModel):
    total_tmu: float
    total_seconds: float
    total_minutes: float
    movements_assigned: int
    movements_pending: int
    total_movements: int
    completion_percentage: float


# --- Analysis ---
class AnalysisSettings(BaseModel):
    confidence_threshold: float = 1.01
    frame_sample_rate: int = 1
    use_hand_tracking: bool = True
    detect_multi_movements: bool = True
    use_learning: bool = True
    analysis_mode: str = "video_clips"


class AnalysisStatusResponse(BaseModel):
    status: str  # idle, running, complete, error
    progress: float = 0.0
    current_segment: int = 0
    total_segments: int = 0
    message: str = ""


# --- Annotated Video ---
class AnnotationOptions(BaseModel):
    show_skeleton: bool = True
    show_annotations: bool = True
    apply_slowdown: bool = True


class EfficiencyMovement(BaseModel):
    segment_id: int
    code: str
    actual_time: float
    gsd_time: float
    ratio: float
    time_lost: float


class EfficiencySummaryResponse(BaseModel):
    total_movements: int = 0
    efficient_count: int = 0
    slow_count: int = 0
    inefficient_count: int = 0
    efficiency_percentage: float = 0.0
    total_time_saved: float = 0.0
    total_time_lost: float = 0.0
    inefficient_movements: List[EfficiencyMovement] = []


# --- GSD Database ---
class GSDCodeResponse(BaseModel):
    code: str
    description: str
    category: str
    time_tmu: float
    time_seconds: Optional[float] = None
    distance_cm: Optional[float] = None
    hand: Optional[str] = None
    difficulty: Optional[str] = None


class GSDStatisticsResponse(BaseModel):
    total_codes: int
    categories: int


# --- Learning System ---
class LearningStatsResponse(BaseModel):
    total_corrections: int
    unique_videos: int
    accuracy_improvements: Dict[str, Any] = {}


# --- History ---
class SessionHistoryItem(BaseModel):
    session_id: str
    created_at: str
    video_filename: Optional[str] = None
    duration_seconds: Optional[float] = None
    resolution: Optional[str] = None
    segment_count: int = 0
    movement_count: int = 0


# --- Progress WebSocket ---
class ProgressMessage(BaseModel):
    type: str  # progress, complete, error
    current: Optional[int] = None
    total: Optional[int] = None
    message: str = ""
    features_used: Optional[List[str]] = None


# --- Auth ---
class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=6, max_length=128)
    full_name: str = Field(..., min_length=1, max_length=255)


class LoginRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: "UserResponse"


class RefreshRequest(BaseModel):
    refresh_token: str


class UserResponse(BaseModel):
    id: int
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: str = ""


class UpdateProfileRequest(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=255)
    email: str = Field(..., min_length=3, max_length=255)


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=6, max_length=128)


class AdminUpdateUserRequest(BaseModel):
    role: Optional[str] = None
    is_active: Optional[bool] = None


# --- TMU Prediction ---
class BillOfLabourMotion(BaseModel):
    ln: int
    code: str
    title: str
    freq: int
    manual_tmu: float
    machine_tmu: float = 0.0
    bundle_tmu: float = 0.0


class ExtractedReport(BaseModel):
    operation_code: str = ""
    operation_title: str = ""
    description: str = ""
    pair_pack_size: int = 0
    total_manual_tmu: float = 0.0
    motions: List[BillOfLabourMotion] = []


class PredictedMotion(BaseModel):
    ln: int
    code: str
    title: str
    predicted_freq: int
    manual_tmu_per_freq: float
    total_manual_tmu: float
    freq_changed: bool = False
    reasoning: str = ""


class TMUPredictionResponse(BaseModel):
    target_pair_pack: int
    operation_title: str = ""
    source_reports: List[ExtractedReport] = []
    predicted_motions: List[PredictedMotion] = []
    total_predicted_tmu: float = 0.0
    total_predicted_seconds: float = 0.0
    total_predicted_minutes: float = 0.0
    confidence_notes: str = ""
