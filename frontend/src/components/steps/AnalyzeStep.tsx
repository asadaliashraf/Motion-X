import { useState, useEffect, useRef } from 'react'
import { useAnalysisStore } from '../../stores/analysisStore'
import { useAuthStore } from '../../stores/authStore'
import { startFullAnalysis, getAnalysisStatus, getMovements } from '../../api/client'
import { useAnalysisWebSocket } from '../../hooks/useWebSocket'
import { GlassCard } from '../common/GlassCard'
import { ProgressBar } from '../common/ProgressBar'
import { Brain, Loader } from 'lucide-react'

export function AnalyzeStep() {
  const [error, setError] = useState<string | null>(null)
  const user = useAuthStore((s) => s.user)
  const isViewer = user?.role === 'viewer'
  const sessionId = useAnalysisStore((s) => s.sessionId)
  const isAnalyzing = useAnalysisStore((s) => s.isAnalyzing)
  const setIsAnalyzing = useAnalysisStore((s) => s.setIsAnalyzing)
  const analysisProgress = useAnalysisStore((s) => s.analysisProgress)
  const setAnalysisProgress = useAnalysisStore((s) => s.setAnalysisProgress)
  const analysisComplete = useAnalysisStore((s) => s.analysisComplete)
  const setAnalysisComplete = useAnalysisStore((s) => s.setAnalysisComplete)
  const setMovements = useAnalysisStore((s) => s.setMovements)
  const movements = useAnalysisStore((s) => s.movements)
  const advanceStep = useAnalysisStore((s) => s.advanceStep)

  // WebSocket for real-time progress
  useAnalysisWebSocket()

  // Polling fallback
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null)

  useEffect(() => {
    if (isAnalyzing && sessionId) {
      pollRef.current = setInterval(async () => {
        try {
          const status = await getAnalysisStatus(sessionId)
          if (status.status === 'running') {
            setAnalysisProgress({
              current: status.current_segment,
              total: status.total_segments,
              message: status.message,
            })
          } else if (status.status === 'complete') {
            setIsAnalyzing(false)
            setAnalysisComplete(true)
            setAnalysisProgress(null)
            const movs = await getMovements(sessionId)
            setMovements(movs)
            if (pollRef.current) clearInterval(pollRef.current)
          } else if (status.status === 'error') {
            setIsAnalyzing(false)
            setError(status.message)
            if (pollRef.current) clearInterval(pollRef.current)
          }
        } catch {
          // ignore polling errors
        }
      }, 2000)
    }
    return () => {
      if (pollRef.current) clearInterval(pollRef.current)
    }
  }, [isAnalyzing, sessionId])

  const handleAnalyze = async () => {
    if (!sessionId) return
    setError(null)
    setIsAnalyzing(true)
    setAnalysisProgress(null)

    try {
      await startFullAnalysis(sessionId)
    } catch (e: unknown) {
      setIsAnalyzing(false)
      setError(e instanceof Error ? e.message : 'Analysis failed to start')
    }
  }

  // Auto advance only when analysis finishes during THIS session (not when revisiting)
  const wasAlreadyComplete = useRef(analysisComplete)
  useEffect(() => {
    if (analysisComplete && movements.length > 0 && !wasAlreadyComplete.current) {
      wasAlreadyComplete.current = true
      advanceStep()
    }
  }, [analysisComplete, movements.length])

  return (
    <div>
      <GlassCard>
        <h2 style={{ margin: '0 0 8px', fontSize: 20, fontWeight: 600 }}>Analyze Video</h2>
        <p style={{ margin: '0 0 24px', color: 'var(--text-secondary)', fontSize: 14 }}>
          AI analyzes the full video and identifies each individual GSD micro-motion with timestamps
        </p>

        {isViewer ? (
          <div style={{ padding: '10px 14px', borderRadius: 8, background: 'rgba(156,163,175,0.1)', color: 'var(--text-secondary)', fontSize: 13, marginBottom: 16 }}>
            Viewer access — analysis requires Analyst or Admin role
          </div>
        ) : (
          <button
            className="btn-primary"
            onClick={handleAnalyze}
            disabled={isAnalyzing}
            style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 16 }}
          >
            {isAnalyzing ? <Loader size={16} style={{ animation: 'spin 1s linear infinite' }} /> : <Brain size={16} />}
            {isAnalyzing ? 'Analyzing...' : 'Analyze Video'}
          </button>
        )}

        {/* Progress */}
        {isAnalyzing && (
          <div style={{ marginTop: 16 }}>
            <ProgressBar
              progress={analysisProgress?.total ? analysisProgress.current / analysisProgress.total : 0}
              label={analysisProgress?.message || 'Preparing video for AI analysis...'}
            />
          </div>
        )}

        {/* Complete */}
        {analysisComplete && movements.length > 0 && (
          <div style={{ marginTop: 16, padding: 12, background: 'rgba(16,185,129,0.1)', borderRadius: 10, color: 'var(--accent-green)', fontSize: 13 }}>
            Analysis complete! {movements.length} GSD elements identified.
          </div>
        )}

        {error && (
          <div style={{ marginTop: 16, padding: 12, background: 'rgba(239,68,68,0.1)', borderRadius: 10, color: 'var(--accent-red)', fontSize: 13 }}>
            {error}
          </div>
        )}
      </GlassCard>
    </div>
  )
}
