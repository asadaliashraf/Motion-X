export interface VideoMetadata {
  fps: number
  frame_count: number
  duration_seconds: number
  width: number
  height: number
  resolution: string
}

export interface MotionSegment {
  segment_id: number
  start_frame: number
  end_frame: number
  start_time: number
  end_time: number
  duration: number
  motion_intensity: number
  key_frame: number
}

export interface AISuggestion {
  code: string
  description: string
  confidence: number
  reasoning: string
  time_tmu: number
  learned_boost: boolean
  learned_suggestion: boolean
}

export interface Movement {
  segment_id: number
  start_time: number
  end_time: number
  duration: number
  movement_description: string
  hand_usage: string
  ai_suggestions: AISuggestion[]
  assigned_code: string | null
  assigned_tmu: number
  confidence: number
  status: string
  notes: string
}

export interface ReviewSummary {
  auto_accepted: number
  pending: number
  confirmed: number
  modified: number
  rejected: number
  total: number
}

export interface CycleTime {
  total_tmu: number
  total_seconds: number
  total_minutes: number
  movements_assigned: number
  movements_pending: number
  total_movements: number
  completion_percentage: number
}

export interface EfficiencyMovement {
  segment_id: number
  code: string
  actual_time: number
  gsd_time: number
  ratio: number
  time_lost: number
}

export interface EfficiencySummary {
  total_movements: number
  efficient_count: number
  slow_count: number
  inefficient_count: number
  efficiency_percentage: number
  total_time_saved: number
  total_time_lost: number
  inefficient_movements: EfficiencyMovement[]
}

export interface GSDCode {
  code: string
  description: string
  category: string
  time_tmu: number
  time_seconds: number | null
  distance_cm: number | null
  hand: string | null
  difficulty: string | null
}

export interface GSDStatistics {
  total_codes: number
  categories: number
}

export interface AnalysisSettings {
  confidence_threshold: number
  frame_sample_rate: number
  use_hand_tracking: boolean
  detect_multi_movements: boolean
  use_learning: boolean
  analysis_mode: string
}

export interface AnalysisStatus {
  status: string
  progress: number
  current_segment: number
  total_segments: number
  message: string
}

export interface LearningStats {
  total_corrections: number
  unique_videos: number
}

export interface SessionHistoryItem {
  session_id: string
  created_at: string
  video_filename: string | null
  duration_seconds: number | null
  resolution: string | null
  segment_count: number
  movement_count: number
}

export interface ProgressMessage {
  type: 'progress' | 'complete' | 'error' | 'pong'
  current?: number
  total?: number
  message?: string
  movements_count?: number
  features_used?: string[]
}

export interface User {
  id: number
  email: string
  full_name: string
  role: 'admin' | 'analyst' | 'viewer'
  is_active: boolean
  created_at?: string
}

export interface TokenResponse {
  access_token: string
  refresh_token: string
  token_type: string
  user: User
}

// TMU Prediction
export interface BillOfLabourMotion {
  ln: number
  code: string
  title: string
  freq: number
  manual_tmu: number
  machine_tmu: number
  bundle_tmu: number
}

export interface ExtractedReport {
  operation_code: string
  operation_title: string
  description: string
  pair_pack_size: number
  total_manual_tmu: number
  motions: BillOfLabourMotion[]
}

export interface PredictedMotion {
  ln: number
  code: string
  title: string
  predicted_freq: number
  manual_tmu_per_freq: number
  total_manual_tmu: number
  freq_changed: boolean
  reasoning: string
}

export interface TMUPredictionResponse {
  target_pair_pack: number
  operation_title: string
  source_reports: ExtractedReport[]
  predicted_motions: PredictedMotion[]
  total_predicted_tmu: number
  total_predicted_seconds: number
  total_predicted_minutes: number
  confidence_notes: string
}
