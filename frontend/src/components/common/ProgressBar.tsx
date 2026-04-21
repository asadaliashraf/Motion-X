interface ProgressBarProps {
  progress: number // 0-1
  label?: string
}

export function ProgressBar({ progress, label }: ProgressBarProps) {
  const pct = Math.round(progress * 100)
  return (
    <div>
      {label && (
        <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 6 }}>
          <span style={{ fontSize: 13, color: 'var(--text-secondary)' }}>{label}</span>
          <span style={{ fontSize: 13, fontWeight: 600, color: 'var(--accent-blue)' }}>{pct}%</span>
        </div>
      )}
      <div className="progress-bar">
        <div className="progress-bar-fill" style={{ width: `${pct}%` }} />
      </div>
    </div>
  )
}
