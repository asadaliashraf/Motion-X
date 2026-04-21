import { Sidebar } from './Sidebar'
import { StepIndicator } from './StepIndicator'
import { useAnalysisStore } from '../../stores/analysisStore'
import { useAuthStore } from '../../stores/authStore'
import { UploadStep } from '../steps/UploadStep'
import { AnalyzeStep } from '../steps/AnalyzeStep'
import { ReviewStep } from '../steps/ReviewStep'
import { AnnotateStep } from '../steps/AnnotateStep'
import { ExportStep } from '../steps/ExportStep'
import { ProfilePage } from '../auth/ProfilePage'
import { AdminPanel } from '../auth/AdminPanel'
import { TMUPrediction } from '../TMUPrediction'
import { UserMenu } from '../auth/UserMenu'
import { Film } from 'lucide-react'

const stepComponents = [
  UploadStep,
  AnalyzeStep,
  ReviewStep,
  AnnotateStep,
  ExportStep,
]

export function AppShell() {
  const currentStep = useAnalysisStore((s) => s.currentStep)
  const appView = useAuthStore((s) => s.appView)
  const StepComponent = stepComponents[currentStep]

  return (
    <div style={{ display: 'flex', minHeight: '100vh' }}>
      <Sidebar />
      <main style={{ flex: 1, padding: '24px 32px', overflowY: 'auto' }}>
        {/* Header */}
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 24 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <div style={{
              width: 42,
              height: 42,
              borderRadius: 12,
              background: 'linear-gradient(135deg, var(--accent-blue), var(--accent-purple))',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
            }}>
              <Film size={22} color="white" />
            </div>
            <div>
              <h1 style={{ margin: 0, fontSize: 22, fontWeight: 700, letterSpacing: '-0.02em' }}>
                Motion X
              </h1>
              <p style={{ margin: 0, fontSize: 13, color: 'var(--text-secondary)' }}>
                AI-powered analysis of sock packing operations
              </p>
            </div>
          </div>
          <UserMenu />
        </div>

        {appView === 'profile' ? (
          <ProfilePage />
        ) : appView === 'admin' ? (
          <AdminPanel />
        ) : appView === 'tmu-prediction' ? (
          <TMUPrediction />
        ) : (
          <>
            <StepIndicator />
            <StepComponent />
          </>
        )}
      </main>
    </div>
  )
}
