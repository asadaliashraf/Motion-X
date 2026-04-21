import { useState, useEffect } from 'react'
import { useAnalysisStore } from '../../stores/analysisStore'
import { useAuthStore } from '../../stores/authStore'
import { generateAnnotatedVideo, getEfficiencySummary } from '../../api/client'
import { GlassCard } from '../common/GlassCard'
import { MetricCard } from '../common/MetricCard'
import { Film, Loader, CheckCircle, AlertTriangle, TrendingDown } from 'lucide-react'

export function AnnotateStep() {
  const [error, setError] = useState<string | null>(null)
  const user = useAuthStore((s) => s.user)
  const isViewer = user?.role === 'viewer'
  const [showSkeleton, setShowSkeleton] = useState(true)
  const [showAnnotations, setShowAnnotations] = useState(true)
  const [applySlowdown, setApplySlowdown] = useState(true)

  const sessionId = useAnalysisStore((s) => s.sessionId)
  const annotatedVideoReady = useAnalysisStore((s) => s.annotatedVideoReady)
  const setAnnotatedVideoReady = useAnalysisStore((s) => s.setAnnotatedVideoReady)
  const isGeneratingVideo = useAnalysisStore((s) => s.isGeneratingVideo)
  const setIsGeneratingVideo = useAnalysisStore((s) => s.setIsGeneratingVideo)
  const efficiencySummary = useAnalysisStore((s) => s.efficiencySummary)
  const setEfficiencySummary = useAnalysisStore((s) => s.setEfficiencySummary)

  useEffect(() => {
    if (sessionId) {
      getEfficiencySummary(sessionId).then(setEfficiencySummary).catch(() => {})
    }
  }, [sessionId])

  const handleGenerate = async () => {
    if (!sessionId) return
    setError(null)
    setIsGeneratingVideo(true)

    try {
      await generateAnnotatedVideo(sessionId, {
        show_skeleton: showSkeleton,
        show_annotations: showAnnotations,
        apply_slowdown: applySlowdown,
      })
      setAnnotatedVideoReady(true)
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Failed to generate video')
    } finally {
      setIsGeneratingVideo(false)
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      {/* Efficiency Summary */}
      {efficiencySummary && (
        <GlassCard>
          <h2 style={{ margin: '0 0 16px', fontSize: 20, fontWeight: 600 }}>Efficiency Summary</h2>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 12, marginBottom: 16 }}>
            <MetricCard label="Efficient" value={efficiencySummary.efficient_count} icon={<CheckCircle size={18} />} color="var(--accent-green)" />
            <MetricCard label="Slow" value={efficiencySummary.slow_count} icon={<AlertTriangle size={18} />} color="var(--accent-orange)" />
            <MetricCard label="Inefficient" value={efficiencySummary.inefficient_count} icon={<TrendingDown size={18} />} color="var(--accent-red)" />
            <MetricCard label="Efficiency" value={`${efficiencySummary.efficiency_percentage.toFixed(0)}%`} color="var(--accent-blue)" />
          </div>

          {efficiencySummary.inefficient_movements.length > 0 && (
            <div style={{ padding: 12, background: 'rgba(245,158,11,0.08)', borderRadius: 10, fontSize: 13 }}>
              <div style={{ color: 'var(--accent-orange)', fontWeight: 600, marginBottom: 8 }}>
                {efficiencySummary.inefficient_movements.length} inefficient movements detected
              </div>
              {efficiencySummary.inefficient_movements.map((m) => (
                <div key={m.segment_id} style={{ display: 'flex', justifyContent: 'space-between', padding: '4px 0', color: 'var(--text-secondary)' }}>
                  <span>Segment {m.segment_id} ({m.code})</span>
                  <span>Actual: {m.actual_time.toFixed(2)}s | GSD: {m.gsd_time.toFixed(2)}s | Lost: {m.time_lost.toFixed(2)}s</span>
                </div>
              ))}
            </div>
          )}
        </GlassCard>
      )}

      {/* Video Generation */}
      <GlassCard>
        <h2 style={{ margin: '0 0 16px', fontSize: 20, fontWeight: 600 }}>Generate Annotated Video</h2>

        {isViewer ? (
          <div style={{ padding: '10px 14px', borderRadius: 8, background: 'rgba(156,163,175,0.1)', color: 'var(--text-secondary)', fontSize: 13 }}>
            Viewer access — generating annotated video requires Analyst or Admin role
          </div>
        ) : (
          <>
            <div style={{ display: 'flex', gap: 24, marginBottom: 20 }}>
              <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 13, cursor: 'pointer' }}>
                <input type="checkbox" checked={showSkeleton} onChange={(e) => setShowSkeleton(e.target.checked)} />
                Hand Skeleton
              </label>
              <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 13, cursor: 'pointer' }}>
                <input type="checkbox" checked={showAnnotations} onChange={(e) => setShowAnnotations(e.target.checked)} />
                GSD Annotations
              </label>
              <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 13, cursor: 'pointer' }}>
                <input type="checkbox" checked={applySlowdown} onChange={(e) => setApplySlowdown(e.target.checked)} />
                Slow-motion on Inefficient
              </label>
            </div>

            <button
              className="btn-primary"
              onClick={handleGenerate}
              disabled={isGeneratingVideo}
              style={{ display: 'flex', alignItems: 'center', gap: 8 }}
            >
              {isGeneratingVideo ? <Loader size={16} style={{ animation: 'spin 1s linear infinite' }} /> : <Film size={16} />}
              {isGeneratingVideo ? 'Generating...' : 'Generate Annotated Video'}
            </button>
          </>
        )}

        {annotatedVideoReady && sessionId && (
          <div style={{ marginTop: 20 }}>
            <video controls src={`/api/export/annotate/stream?session_id=${sessionId}&t=${Date.now()}`} style={{ width: '100%', borderRadius: 12 }} />
            <a
              href={`/api/export/annotate/stream?session_id=${sessionId}`}
              download="annotated_video.mp4"
              className="btn-secondary"
              style={{ display: 'inline-block', marginTop: 12, textDecoration: 'none' }}
            >
              Download Annotated Video
            </a>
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
