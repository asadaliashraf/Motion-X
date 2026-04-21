import { useState } from 'react'
import { useAnalysisStore } from '../../stores/analysisStore'
import { useAuthStore } from '../../stores/authStore'
import { detectMovements } from '../../api/client'
import { GlassCard } from '../common/GlassCard'
import { Scan, Loader } from 'lucide-react'

export function DetectStep() {
  const [error, setError] = useState<string | null>(null)
  const user = useAuthStore((s) => s.user)
  const isViewer = user?.role === 'viewer'
  const sessionId = useAnalysisStore((s) => s.sessionId)
  const segments = useAnalysisStore((s) => s.segments)
  const setSegments = useAnalysisStore((s) => s.setSegments)
  const isDetecting = useAnalysisStore((s) => s.isDetecting)
  const setIsDetecting = useAnalysisStore((s) => s.setIsDetecting)
  const advanceStep = useAnalysisStore((s) => s.advanceStep)

  const handleDetect = async () => {
    if (!sessionId) return
    setError(null)
    setIsDetecting(true)

    try {
      const result = await detectMovements(sessionId)
      setSegments(result.segments)
      advanceStep()
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Detection failed')
    } finally {
      setIsDetecting(false)
    }
  }

  return (
    <div>
      <GlassCard>
        <h2 style={{ margin: '0 0 8px', fontSize: 20, fontWeight: 600 }}>Detect Movements</h2>
        <p style={{ margin: '0 0 24px', color: 'var(--text-secondary)', fontSize: 14 }}>
          Automatically detect individual movement segments in the video
        </p>

        {isViewer ? (
          <div style={{ padding: '10px 14px', borderRadius: 8, background: 'rgba(156,163,175,0.1)', color: 'var(--text-secondary)', fontSize: 13 }}>
            Viewer access — detection requires Analyst or Admin role
          </div>
        ) : (
          <button
            className="btn-primary"
            onClick={handleDetect}
            disabled={isDetecting}
            style={{ display: 'flex', alignItems: 'center', gap: 8 }}
          >
            {isDetecting ? <Loader size={16} className="animate-spin" /> : <Scan size={16} />}
            {isDetecting ? 'Detecting...' : 'Detect Movements'}
          </button>
        )}

        {error && (
          <div style={{ marginTop: 16, padding: 12, background: 'rgba(239,68,68,0.1)', borderRadius: 10, color: 'var(--accent-red)', fontSize: 13 }}>
            {error}
          </div>
        )}

        {segments.length > 0 && (
          <div style={{ marginTop: 24 }}>
            <div style={{ marginBottom: 12 }}>
              <span className="badge badge-green">{segments.length} segments detected</span>
            </div>
            <div style={{ overflowX: 'auto' }}>
              <table>
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Start (s)</th>
                    <th>End (s)</th>
                    <th>Duration (s)</th>
                    <th>Motion</th>
                  </tr>
                </thead>
                <tbody>
                  {segments.map((seg) => (
                    <tr key={seg.segment_id}>
                      <td style={{ fontWeight: 600 }}>{seg.segment_id}</td>
                      <td>{seg.start_time.toFixed(2)}</td>
                      <td>{seg.end_time.toFixed(2)}</td>
                      <td>{seg.duration.toFixed(2)}</td>
                      <td>
                        <div style={{
                          width: 60,
                          height: 6,
                          background: 'rgba(255,255,255,0.06)',
                          borderRadius: 3,
                          overflow: 'hidden',
                        }}>
                          <div style={{
                            width: `${Math.min(seg.motion_intensity * 500, 100)}%`,
                            height: '100%',
                            background: seg.motion_intensity > 0.1 ? 'var(--accent-green)' : 'var(--accent-orange)',
                            borderRadius: 3,
                          }} />
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </GlassCard>
    </div>
  )
}
