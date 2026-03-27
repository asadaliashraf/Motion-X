import { useEffect } from 'react'
import { AppShell } from './components/layout/AppShell'
import { LoginPage } from './components/auth/LoginPage'
import { RegisterPage } from './components/auth/RegisterPage'
import { useAuthStore } from './stores/authStore'

function App() {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated)
  const isLoading = useAuthStore((s) => s.isLoading)
  const authView = useAuthStore((s) => s.authView)
  const hydrateFromStorage = useAuthStore((s) => s.hydrateFromStorage)

  useEffect(() => {
    hydrateFromStorage()
  }, [hydrateFromStorage])

  if (isLoading) {
    return (
      <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', background: 'var(--bg-primary)' }}>
        <div style={{ color: 'var(--text-secondary)', fontSize: 16 }}>Loading...</div>
      </div>
    )
  }

  if (!isAuthenticated) {
    return authView === 'register' ? <RegisterPage /> : <LoginPage />
  }

  return <AppShell />
}

export default App
