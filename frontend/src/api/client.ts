import axios from 'axios'
import type {
  VideoMetadata, MotionSegment, Movement, ReviewSummary,
  CycleTime, EfficiencySummary, GSDCode, GSDStatistics,
  AnalysisSettings, AnalysisStatus, LearningStats, SessionHistoryItem,
  User, TokenResponse, TMUPredictionResponse
} from './types'

const api = axios.create({
  baseURL: '/api',
  headers: { 'Content-Type': 'application/json' },
})

// Request interceptor: attach JWT token
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// Shared refresh promise — prevents multiple concurrent 401s from each
// triggering their own refresh call (race condition / token rotation conflict).
let _refreshPromise: Promise<string> | null = null

function _clearAuth() {
  localStorage.removeItem('access_token')
  localStorage.removeItem('refresh_token')
  localStorage.removeItem('user')
  window.location.reload()
}

// Response interceptor: auto-refresh on 401
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config
    if (error.response?.status === 401 && !originalRequest._retry) {
      originalRequest._retry = true
      const refreshToken = localStorage.getItem('refresh_token')
      if (!refreshToken) {
        _clearAuth()
        return Promise.reject(error)
      }

      try {
        if (!_refreshPromise) {
          _refreshPromise = axios
            .post('/api/auth/refresh', { refresh_token: refreshToken })
            .then(({ data }) => {
              localStorage.setItem('access_token', data.access_token)
              localStorage.setItem('refresh_token', data.refresh_token)
              localStorage.setItem('user', JSON.stringify(data.user))
              return data.access_token as string
            })
            .finally(() => {
              _refreshPromise = null
            })
        }

        const newToken = await _refreshPromise
        originalRequest.headers.Authorization = `Bearer ${newToken}`
        return api(originalRequest)
      } catch {
        _clearAuth()
        return Promise.reject(error)
      }
    }
    return Promise.reject(error)
  }
)

// Auth
export async function registerUser(email: string, password: string, full_name: string): Promise<TokenResponse> {
  const { data } = await api.post('/auth/register', { email, password, full_name })
  return data
}

export async function loginUser(email: string, password: string): Promise<TokenResponse> {
  const { data } = await api.post('/auth/login', { email, password })
  return data
}

export async function getMe(): Promise<User> {
  const { data } = await api.get('/auth/me')
  return data
}

export async function updateProfile(full_name: string, email: string): Promise<User> {
  const { data } = await api.put('/auth/profile', { full_name, email })
  return data
}

export async function changePassword(current_password: string, new_password: string): Promise<void> {
  await api.put('/auth/password', { current_password, new_password })
}

export async function listUsers(): Promise<User[]> {
  const { data } = await api.get('/auth/users')
  return data
}

export async function adminUpdateUser(userId: number, updates: { role?: string; is_active?: boolean }): Promise<void> {
  await api.put(`/auth/users/${userId}`, updates)
}

// Session
export async function createSession(): Promise<string> {
  const { data } = await api.post('/session')
  return data.session_id
}

// Video
export async function uploadVideo(file: File, sessionId: string): Promise<{ session_id: string; metadata: VideoMetadata }> {
  const formData = new FormData()
  formData.append('file', file)
  const { data } = await api.post('/video/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data', 'X-Session-ID': sessionId },
  })
  return data
}

export function getVideoStreamUrl(sessionId: string): string {
  return `/api/video/stream?session_id=${sessionId}`
}

// Analysis
export async function detectMovements(sessionId: string): Promise<{ segments: MotionSegment[]; total_segments: number }> {
  const { data } = await api.post('/analysis/detect', null, {
    headers: { 'X-Session-ID': sessionId },
  })
  return data
}

export async function startAnalysis(sessionId: string): Promise<void> {
  await api.post('/analysis/analyze', null, {
    headers: { 'X-Session-ID': sessionId },
  })
}

export async function startFullAnalysis(sessionId: string): Promise<void> {
  await api.post('/analysis/full-analyze', null, {
    headers: { 'X-Session-ID': sessionId },
  })
}

export async function getAnalysisStatus(sessionId: string): Promise<AnalysisStatus> {
  const { data } = await api.get('/analysis/status', {
    headers: { 'X-Session-ID': sessionId },
  })
  return data
}

// Movements
export async function getMovements(sessionId: string): Promise<Movement[]> {
  const { data } = await api.get('/movements', {
    headers: { 'X-Session-ID': sessionId },
  })
  return data
}

export async function getPendingMovements(sessionId: string): Promise<Movement[]> {
  const { data } = await api.get('/movements/pending', {
    headers: { 'X-Session-ID': sessionId },
  })
  return data
}

export async function getReviewSummary(sessionId: string): Promise<ReviewSummary> {
  const { data } = await api.get('/movements/summary', {
    headers: { 'X-Session-ID': sessionId },
  })
  return data
}

export async function getCycleTime(sessionId: string): Promise<CycleTime> {
  const { data } = await api.get('/movements/cycle-time', {
    headers: { 'X-Session-ID': sessionId },
  })
  return data
}

export async function confirmMovement(sessionId: string, segmentId: number, code: string): Promise<Movement> {
  const { data } = await api.put(`/movements/${segmentId}/confirm`, {
    code,
    confirmed_by_human: true,
  }, {
    headers: { 'X-Session-ID': sessionId },
  })
  return data
}

// Export
export function getExportUrl(format: string): string {
  return `/api/export/${format}`
}

export async function downloadExport(sessionId: string, format: string): Promise<Blob> {
  const { data } = await api.get(`/export/${format}`, {
    headers: { 'X-Session-ID': sessionId },
    responseType: 'blob',
  })
  return data
}

export async function generatePdf(sessionId: string): Promise<Blob> {
  const { data } = await api.post('/export/pdf', null, {
    headers: { 'X-Session-ID': sessionId },
    responseType: 'blob',
  })
  return data
}

// Annotated Video
export async function generateAnnotatedVideo(sessionId: string, options: {
  show_skeleton: boolean
  show_annotations: boolean
  apply_slowdown: boolean
}): Promise<void> {
  await api.post('/export/annotate/generate', options, {
    headers: { 'X-Session-ID': sessionId },
  })
}

export function getAnnotatedVideoUrl(sessionId: string): string {
  return `/api/export/annotate/stream?session_id=${sessionId}`
}

export async function getEfficiencySummary(sessionId: string): Promise<EfficiencySummary> {
  const { data } = await api.get('/export/annotate/efficiency', {
    headers: { 'X-Session-ID': sessionId },
  })
  return data
}

// GSD Database
export async function searchGSDCodes(query: string, category?: string): Promise<GSDCode[]> {
  const params: Record<string, string> = { q: query }
  if (category) params.category = category
  const { data } = await api.get('/gsd/search', { params })
  return data
}

export async function getGSDCategories(): Promise<string[]> {
  const { data } = await api.get('/gsd/categories')
  return data.categories
}

export async function getGSDStatistics(): Promise<GSDStatistics> {
  const { data } = await api.get('/gsd/statistics')
  return data
}

// Settings
export async function getSettings(sessionId: string): Promise<AnalysisSettings> {
  const { data } = await api.get('/settings', {
    headers: { 'X-Session-ID': sessionId },
  })
  return data
}

export async function updateSettings(sessionId: string, settings: Partial<AnalysisSettings>): Promise<void> {
  await api.put('/settings', settings, {
    headers: { 'X-Session-ID': sessionId },
  })
}

// Learning
export async function getLearningStats(): Promise<LearningStats> {
  const { data } = await api.get('/settings/learning/stats')
  return data
}

// History
export async function listHistory(): Promise<SessionHistoryItem[]> {
  const { data } = await api.get('/history')
  return data
}

export async function loadHistorySession(sessionId: string): Promise<{ session_id: string; segments: number; movements: number }> {
  const { data } = await api.get(`/history/${sessionId}`)
  return data
}

export async function deleteHistorySession(sessionId: string): Promise<void> {
  await api.delete(`/history/${sessionId}`)
}

// TMU Prediction
export async function predictTMU(files: File[], targetPairPack: number): Promise<TMUPredictionResponse> {
  const formData = new FormData()
  files.forEach(f => formData.append('files', f))
  formData.append('target_pair_pack', String(targetPairPack))
  const { data } = await api.post('/tmu-prediction/predict', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 300000,
  })
  return data
}
