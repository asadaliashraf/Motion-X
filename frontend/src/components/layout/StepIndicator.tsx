import { useAnalysisStore } from '../../stores/analysisStore'
import { Upload, Brain, CheckCircle, Film, Download } from 'lucide-react'

const steps = [
  { label: 'Upload', icon: Upload },
  { label: 'Analyze', icon: Brain },
  { label: 'Review', icon: CheckCircle },
  { label: 'Annotate', icon: Film },
  { label: 'Export', icon: Download },
]

export function StepIndicator() {
  const currentStep = useAnalysisStore((s) => s.currentStep)
  const goToStep = useAnalysisStore((s) => s.goToStep)
  const movements = useAnalysisStore((s) => s.movements)
  const videoFile = useAnalysisStore((s) => s.videoFile)

  const canNavigate = (idx: number) => {
    if (idx === 0) return true
    if (idx === 1) return !!videoFile
    if (idx >= 2) return movements.length > 0
    return false
  }

  return (
    <div style={{
      display: 'flex',
      alignItems: 'center',
      gap: 0,
      padding: '16px 24px',
      background: 'var(--bg-card)',
      borderRadius: 16,
      border: '1px solid var(--border-glass)',
      marginBottom: 24,
      overflowX: 'auto',
    }}>
      {steps.map((step, idx) => {
        const Icon = step.icon
        const isActive = idx === currentStep
        const isPast = idx < currentStep
        const isClickable = canNavigate(idx)

        return (
          <div key={step.label} style={{ display: 'flex', alignItems: 'center', flex: 1 }}>
            <button
              onClick={() => isClickable && goToStep(idx)}
              disabled={!isClickable}
              style={{
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                gap: 6,
                background: 'none',
                border: 'none',
                cursor: isClickable ? 'pointer' : 'default',
                opacity: isClickable ? 1 : 0.35,
                padding: '8px 12px',
                borderRadius: 12,
                transition: 'all 0.2s',
                ...(isActive ? { background: 'rgba(59,130,246,0.1)' } : {}),
              }}
            >
              <div style={{
                width: 36,
                height: 36,
                borderRadius: '50%',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                background: isActive
                  ? 'linear-gradient(135deg, var(--accent-blue), var(--accent-purple))'
                  : isPast
                  ? 'rgba(16,185,129,0.2)'
                  : 'rgba(255,255,255,0.05)',
                border: isActive ? 'none' : '1px solid var(--border-glass)',
                transition: 'all 0.3s',
              }}>
                <Icon size={16} color={isActive ? 'white' : isPast ? 'var(--accent-green)' : 'var(--text-secondary)'} />
              </div>
              <span style={{
                fontSize: 11,
                fontWeight: isActive ? 600 : 400,
                color: isActive ? 'var(--accent-blue)' : isPast ? 'var(--accent-green)' : 'var(--text-secondary)',
              }}>
                {step.label}
              </span>
            </button>
            {idx < steps.length - 1 && (
              <div style={{
                flex: 1,
                height: 2,
                background: isPast ? 'var(--accent-green)' : 'var(--border-glass)',
                marginInline: 4,
                borderRadius: 1,
                transition: 'background 0.3s',
              }} />
            )}
          </div>
        )
      })}
    </div>
  )
}
