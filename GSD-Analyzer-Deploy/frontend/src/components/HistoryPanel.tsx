import { useState, useEffect } from 'react'
import { useAnalysisStore } from '../stores/analysisStore'
import { listHistory, loadHistorySession, deleteHistorySession, getMovements } from '../api/client'
import { Trash2, Download, Loader } from 'lucide-react'
import type { SessionHistoryItem } from '../api/types'

export function HistoryPanel() {
  const [sessions, setSessions] = useState<SessionHistoryItem[]>([])
  const [loading, setLoading] = useState(false)
  const [loadingId, setLoadingId] = useState<string | null>(null)

  const setSessionId = useAnalysisStore((s) => s.setSessionId)
  const setMovements = useAnalysisStore((s) => s.setMovements)
  const setAnalysisComplete = useAnalysisStore((s) => s.setAnalysisComplete)
  const setVideoUrl = useAnalysisStore((s) => s.setVideoUrl)
  const goToStep = useAnalysisStore((s) => s.goToStep)

  const fetchHistory = () => {
    setLoading(true)
    listHistory()
      .then(setSessions)
      .catch(() => {})
      .finally(() => setLoading(false))
  }

  useEffect(() => {
    fetchHistory()
  }, [])

  const handleLoad = async (sessionId: string) => {
    setLoadingId(sessionId)
    try {
      await loadHistorySession(sessionId)
      setSessionId(sessionId)
      const movements = await getMovements(sessionId)
      setMovements(movements)
      setAnalysisComplete(true)
      setVideoUrl(`/api/video/stream?session_id=${sessionId}`)
      goToStep(3) // Go to Review step
    } catch {
      // ignore
    } finally {
      setLoadingId(null)
    }
  }

  const handleDelete = async (sessionId: string) => {
    try {
      await deleteHistorySession(sessionId)
      setSessions((prev) => prev.filter((s) => s.session_id !== sessionId))
    } catch {
      // ignore
    }
  }

  const formatDate = (iso: string) => {
    try {
      const d = new Date(iso)
      return d.toLocaleDateString() + ' ' + d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
    } catch {
      return iso
    }
  }

  const formatDuration = (sec: number | null) => {
    if (sec === null || sec === undefined) return '-'
    if (sec < 60) return `${sec.toFixed(1)}s`
    return `${(sec / 60).toFixed(1)}m`
  }

  if (loading) {
    return (
      <div style={{ padding: 12, fontSize: 12, color: 'var(--text-secondary)', textAlign: 'center' }}>
        <Loader size={14} style={{ animation: 'spin 1s linear infinite' }} />
        <div style={{ marginTop: 4 }}>Loading history...</div>
      </div>
    )
  }

  if (sessions.length === 0) {
    return (
      <div style={{ fontSize: 12, color: 'var(--text-secondary)', textAlign: 'center', padding: '8px 0' }}>
        No past sessions found
      </div>
    )
  }

  return (
    <div style={{ maxHeight: 280, overflowY: 'auto' }}>
      {sessions.map((s) => (
        <div
          key={s.session_id}
          className="glass-card"
          style={{
            padding: '10px 12px',
            marginBottom: 8,
            fontSize: 12,
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 4 }}>
            <span style={{ fontWeight: 600, color: 'var(--text-primary)', maxWidth: 160, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
              {s.video_filename || 'Unknown'}
            </span>
            <span style={{ fontSize: 10, color: 'var(--text-secondary)' }}>
              {formatDate(s.created_at)}
            </span>
          </div>

          <div style={{ display: 'flex', gap: 12, color: 'var(--text-secondary)', marginBottom: 6 }}>
            <span>{formatDuration(s.duration_seconds)}</span>
            <span>{s.segment_count} seg</span>
            <span>{s.movement_count} mov</span>
            {s.resolution && <span>{s.resolution}</span>}
          </div>

          <div style={{ display: 'flex', gap: 6 }}>
            <button
              onClick={() => handleLoad(s.session_id)}
              disabled={loadingId === s.session_id}
              style={{
                flex: 1,
                padding: '4px 8px',
                fontSize: 11,
                background: 'var(--accent-blue)',
                color: '#fff',
                border: 'none',
                borderRadius: 6,
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                gap: 4,
                opacity: loadingId === s.session_id ? 0.6 : 1,
              }}
            >
              {loadingId === s.session_id ? <Loader size={12} style={{ animation: 'spin 1s linear infinite' }} /> : <Download size={12} />}
              Load
            </button>
            <button
              onClick={() => handleDelete(s.session_id)}
              style={{
                padding: '4px 8px',
                fontSize: 11,
                background: 'rgba(239,68,68,0.15)',
                color: 'var(--accent-red)',
                border: 'none',
                borderRadius: 6,
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                gap: 4,
              }}
            >
              <Trash2 size={12} />
            </button>
          </div>
        </div>
      ))}
    </div>
  )
}
