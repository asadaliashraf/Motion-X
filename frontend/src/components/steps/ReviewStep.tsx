import { useState, useEffect } from 'react'
import { useAnalysisStore } from '../../stores/analysisStore'
import { useAuthStore } from '../../stores/authStore'
import { getReviewSummary, getCycleTime, confirmMovement, searchGSDCodes } from '../../api/client'
import { GlassCard } from '../common/GlassCard'
import { MetricCard } from '../common/MetricCard'
import type { ReviewSummary, CycleTime, Movement, GSDCode } from '../../api/types'
import { CheckCircle, Clock, AlertCircle, Edit3, Search } from 'lucide-react'

export function ReviewStep() {
  const [activeTab, setActiveTab] = useState<'pending' | 'all' | 'cycle'>('pending')
  const user = useAuthStore((s) => s.user)
  const isViewer = user?.role === 'viewer'
  const [summary, setSummary] = useState<ReviewSummary | null>(null)
  const [cycleTime, setCycleTime] = useState<CycleTime | null>(null)

  const sessionId = useAnalysisStore((s) => s.sessionId)
  const movements = useAnalysisStore((s) => s.movements)
  const updateMovement = useAnalysisStore((s) => s.updateMovement)

  useEffect(() => {
    if (sessionId && movements.length > 0) {
      getReviewSummary(sessionId).then(setSummary).catch(() => {})
      getCycleTime(sessionId).then(setCycleTime).catch(() => {})
    }
  }, [sessionId, movements])

  const pendingMovements = movements.filter((m) => m.status === 'pending')

  return (
    <div>
      <GlassCard>
        <h2 style={{ margin: '0 0 8px', fontSize: 20, fontWeight: 600 }}>Review & Confirm</h2>
        <p style={{ margin: '0 0 20px', color: 'var(--text-secondary)', fontSize: 14 }}>
          Review AI suggestions and confirm or modify GSD code assignments
        </p>

        {/* Summary metrics */}
        {summary && (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 12, marginBottom: 24 }}>
            <MetricCard label="Auto-Accepted" value={summary.auto_accepted} icon={<CheckCircle size={18} />} color="var(--accent-green)" />
            <MetricCard label="Pending" value={summary.pending} icon={<AlertCircle size={18} />} color="var(--accent-orange)" />
            <MetricCard label="Confirmed" value={summary.confirmed} icon={<CheckCircle size={18} />} color="var(--accent-blue)" />
            <MetricCard label="Modified" value={summary.modified} icon={<Edit3 size={18} />} color="var(--accent-purple)" />
          </div>
        )}

        {/* Tabs */}
        <div className="tab-bar">
          <button className={`tab ${activeTab === 'pending' ? 'active' : ''}`} onClick={() => setActiveTab('pending')}>
            Pending Review ({pendingMovements.length})
          </button>
          <button className={`tab ${activeTab === 'all' ? 'active' : ''}`} onClick={() => setActiveTab('all')}>
            All Movements
          </button>
          <button className={`tab ${activeTab === 'cycle' ? 'active' : ''}`} onClick={() => setActiveTab('cycle')}>
            Cycle Time
          </button>
        </div>

        {/* Tab content */}
        {activeTab === 'pending' && (
          <PendingTab
            movements={pendingMovements}
            sessionId={sessionId!}
            readOnly={isViewer}
            onConfirm={(segmentId, updated) => {
              updateMovement(segmentId, updated)
              getReviewSummary(sessionId!).then(setSummary).catch(() => {})
              getCycleTime(sessionId!).then(setCycleTime).catch(() => {})
            }}
          />
        )}

        {activeTab === 'all' && (
          <AllMovementsTab
            movements={movements}
            sessionId={sessionId!}
            readOnly={isViewer}
            onConfirm={(segmentId, updated) => {
              updateMovement(segmentId, updated)
              getReviewSummary(sessionId!).then(setSummary).catch(() => {})
              getCycleTime(sessionId!).then(setCycleTime).catch(() => {})
            }}
          />
        )}

        {activeTab === 'cycle' && cycleTime && <CycleTimeTab cycleTime={cycleTime} movements={movements} />}
      </GlassCard>
    </div>
  )
}

function PendingTab({ movements, sessionId, readOnly, onConfirm }: {
  movements: Movement[]
  sessionId: string
  readOnly?: boolean
  onConfirm: (segmentId: number, updated: Movement) => void
}) {
  if (movements.length === 0) {
    return (
      <div style={{ textAlign: 'center', padding: 40, color: 'var(--accent-green)' }}>
        <CheckCircle size={48} style={{ marginBottom: 12, opacity: 0.6 }} />
        <div style={{ fontSize: 16, fontWeight: 500 }}>All movements have been reviewed!</div>
      </div>
    )
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      {readOnly && (
        <div style={{ padding: '10px 14px', borderRadius: 8, background: 'rgba(156,163,175,0.1)', color: 'var(--text-secondary)', fontSize: 13 }}>
          Viewer access — confirming movements requires Analyst or Admin role
        </div>
      )}
      {movements.map((m) => (
        <MovementReviewCard key={m.segment_id} movement={m} sessionId={sessionId} readOnly={readOnly} onConfirm={onConfirm} />
      ))}
    </div>
  )
}

function MovementReviewCard({ movement, sessionId, readOnly, onConfirm }: {
  movement: Movement
  sessionId: string
  readOnly?: boolean
  onConfirm: (segmentId: number, updated: Movement) => void
}) {
  const [selectedCode, setSelectedCode] = useState<string>('')
  const [searchQuery, setSearchQuery] = useState('')
  const [searchResults, setSearchResults] = useState<GSDCode[]>([])
  const [showSearch, setShowSearch] = useState(false)
  const [confirming, setConfirming] = useState(false)

  useEffect(() => {
    if (searchQuery) {
      searchGSDCodes(searchQuery).then(setSearchResults).catch(() => {})
    }
  }, [searchQuery])

  const handleConfirm = async () => {
    if (!selectedCode) return
    setConfirming(true)
    try {
      const updated = await confirmMovement(sessionId, movement.segment_id, selectedCode)
      onConfirm(movement.segment_id, updated)
    } catch (e) {
      console.error('Confirm failed:', e)
    } finally {
      setConfirming(false)
    }
  }

  return (
    <div className="glass-card" style={{ padding: 20 }}>
      <div style={{ display: 'flex', gap: 24 }}>
        {/* Left: Info */}
        <div style={{ flex: 2 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8 }}>
            <span className="badge badge-orange">Segment {movement.segment_id}</span>
            <span style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
              {movement.start_time.toFixed(1)}s - {movement.end_time.toFixed(1)}s ({movement.duration.toFixed(2)}s)
            </span>
          </div>
          <div style={{ fontSize: 14, marginBottom: 8 }}>{movement.movement_description}</div>
          <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
            Hand: {movement.hand_usage}
          </div>
          {movement.notes && (
            <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginTop: 4 }}>
              Notes: {movement.notes}
            </div>
          )}
        </div>

        {/* Right: Suggestions */}
        <div style={{ flex: 1 }}>
          <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginBottom: 8, fontWeight: 600 }}>AI Suggestions:</div>
          {movement.ai_suggestions.slice(0, 5).map((s, i) => (
            <button
              key={i}
              onClick={() => { setSelectedCode(s.code); setShowSearch(false) }}
              style={{
                display: 'block',
                width: '100%',
                textAlign: 'left',
                padding: '8px 10px',
                marginBottom: 4,
                borderRadius: 8,
                border: selectedCode === s.code ? '1px solid var(--accent-blue)' : '1px solid transparent',
                background: selectedCode === s.code ? 'rgba(59,130,246,0.1)' : 'rgba(255,255,255,0.02)',
                cursor: 'pointer',
                fontSize: 13,
                color: 'var(--text-primary)',
                transition: 'all 0.2s',
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span style={{ fontWeight: 600 }}>{s.code}</span>
                <span style={{
                  color: s.confidence >= 0.8 ? 'var(--accent-green)' : 'var(--accent-orange)',
                  fontSize: 12,
                }}>
                  {Math.round(s.confidence * 100)}%
                </span>
              </div>
              <div style={{ fontSize: 11, color: 'var(--text-secondary)', marginTop: 2 }}>
                {s.time_tmu} TMU {s.learned_boost ? ' [Learned]' : ''}
              </div>
            </button>
          ))}

          {/* Search database */}
          <button
            onClick={() => setShowSearch(!showSearch)}
            style={{
              display: 'flex', alignItems: 'center', gap: 6,
              fontSize: 12, color: 'var(--accent-blue)', background: 'none',
              border: 'none', cursor: 'pointer', marginTop: 8, padding: 0,
            }}
          >
            <Search size={12} /> Search database
          </button>

          {showSearch && (
            <div style={{ marginTop: 8 }}>
              <input
                type="text"
                placeholder="Search GSD codes..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                style={{ marginBottom: 8 }}
              />
              {searchResults.slice(0, 8).map((code, i) => (
                <button
                  key={`${code.code}-${i}`}
                  onClick={() => { setSelectedCode(code.code); setShowSearch(false) }}
                  style={{
                    display: 'block', width: '100%', textAlign: 'left',
                    padding: '6px 8px', marginBottom: 2, borderRadius: 6,
                    border: selectedCode === code.code ? '1px solid var(--accent-blue)' : '1px solid transparent',
                    background: selectedCode === code.code ? 'rgba(59,130,246,0.1)' : 'transparent',
                    cursor: 'pointer', fontSize: 12, color: 'var(--text-primary)',
                  }}
                >
                  <span style={{ fontWeight: 600 }}>{code.code}</span> - {code.description} ({code.time_tmu} TMU)
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Confirm button */}
      {!readOnly && (
        <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: 16, gap: 8, alignItems: 'center' }}>
          {selectedCode && (
            <span style={{ fontSize: 13, color: 'var(--text-secondary)' }}>
              Selected: <strong style={{ color: 'var(--accent-blue)' }}>{selectedCode}</strong>
            </span>
          )}
          <button
            className="btn-primary"
            onClick={handleConfirm}
            disabled={!selectedCode || confirming}
            style={{ padding: '8px 20px' }}
          >
            {confirming ? 'Confirming...' : 'Confirm'}
          </button>
        </div>
      )}
    </div>
  )
}

function AllMovementsTab({ movements, sessionId, readOnly, onConfirm }: {
  movements: Movement[]
  sessionId: string
  readOnly?: boolean
  onConfirm: (segmentId: number, updated: Movement) => void
}) {
  const [editingId, setEditingId] = useState<number | null>(null)

  const statusBadge = (status: string) => {
    const map: Record<string, string> = {
      pending: 'badge-orange',
      auto_accepted: 'badge-green',
      confirmed: 'badge-green',
      modified: 'badge-purple',
      rejected: 'badge-red',
    }
    return <span className={`badge ${map[status] || 'badge-blue'}`}>{status.replace('_', ' ')}</span>
  }

  return (
    <div>
      {!readOnly && (
        <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginBottom: 12 }}>
          Click any row to edit its GSD code assignment
        </div>
      )}

      {!readOnly && editingId !== null && (
        <div style={{ marginBottom: 16 }}>
          <MovementReviewCard
            movement={movements.find((m) => m.segment_id === editingId)!}
            sessionId={sessionId}
            onConfirm={(segmentId, updated) => {
              onConfirm(segmentId, updated)
              setEditingId(null)
            }}
          />
          <button
            onClick={() => setEditingId(null)}
            style={{ marginTop: 8, fontSize: 12, color: 'var(--text-secondary)', background: 'none', border: 'none', cursor: 'pointer', textDecoration: 'underline' }}
          >
            Cancel editing
          </button>
        </div>
      )}

      <div style={{ overflowX: 'auto' }}>
        <table>
          <thead>
            <tr>
              <th>ID</th>
              <th>Status</th>
              <th>Time</th>
              <th>Code</th>
              <th>TMU</th>
              <th>Confidence</th>
              <th>Description</th>
            </tr>
          </thead>
          <tbody>
            {movements.map((m) => (
              <tr
                key={m.segment_id}
                onClick={() => !readOnly && setEditingId(m.segment_id)}
                style={{
                  cursor: readOnly ? 'default' : 'pointer',
                  background: editingId === m.segment_id ? 'rgba(59,130,246,0.08)' : undefined,
                  transition: 'background 0.15s',
                }}
              >
                <td style={{ fontWeight: 600 }}>{m.segment_id}</td>
                <td>{statusBadge(m.status)}</td>
                <td style={{ fontSize: 13, color: 'var(--text-secondary)' }}>
                  {m.start_time.toFixed(1)}-{m.end_time.toFixed(1)}s
                </td>
                <td style={{ fontWeight: 600, color: 'var(--accent-blue)' }}>{m.assigned_code || '-'}</td>
                <td>{m.assigned_tmu || '-'}</td>
                <td>
                  <span style={{ color: m.confidence >= 0.8 ? 'var(--accent-green)' : 'var(--accent-orange)' }}>
                    {Math.round(m.confidence * 100)}%
                  </span>
                </td>
                <td style={{ fontSize: 13, color: 'var(--text-secondary)', maxWidth: 200, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  {m.movement_description}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

function CycleTimeTab({ cycleTime, movements }: { cycleTime: CycleTime; movements: Movement[] }) {
  // Group movements by code
  const codeGroups: Record<string, { count: number; tmu: number }> = {}
  movements.filter((m) => m.assigned_code).forEach((m) => {
    if (!codeGroups[m.assigned_code!]) {
      codeGroups[m.assigned_code!] = { count: 0, tmu: 0 }
    }
    codeGroups[m.assigned_code!].count++
    codeGroups[m.assigned_code!].tmu += m.assigned_tmu
  })

  return (
    <div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 12, marginBottom: 24 }}>
        <MetricCard label="Total TMU" value={cycleTime.total_tmu.toFixed(1)} icon={<Clock size={18} />} color="var(--accent-blue)" />
        <MetricCard label="Total Time" value={`${cycleTime.total_seconds.toFixed(2)}s`} color="var(--accent-green)" />
        <MetricCard label="Completion" value={`${cycleTime.completion_percentage.toFixed(0)}%`} color="var(--accent-purple)" />
      </div>

      {cycleTime.movements_pending > 0 && (
        <div style={{ padding: 12, background: 'rgba(245,158,11,0.1)', borderRadius: 10, color: 'var(--accent-orange)', fontSize: 13, marginBottom: 20 }}>
          {cycleTime.movements_pending} movements still need review
        </div>
      )}

      <h3 style={{ fontSize: 16, fontWeight: 600, marginBottom: 12 }}>Code Breakdown</h3>
      <table>
        <thead>
          <tr>
            <th>Code</th>
            <th>Count</th>
            <th>TMU</th>
            <th>Time (s)</th>
          </tr>
        </thead>
        <tbody>
          {Object.entries(codeGroups)
            .sort(([, a], [, b]) => b.tmu - a.tmu)
            .map(([code, data]) => (
              <tr key={code}>
                <td style={{ fontWeight: 600, color: 'var(--accent-blue)' }}>{code}</td>
                <td>{data.count}</td>
                <td>{data.tmu.toFixed(1)}</td>
                <td>{(data.tmu * 0.036).toFixed(2)}</td>
              </tr>
            ))}
        </tbody>
      </table>
    </div>
  )
}
