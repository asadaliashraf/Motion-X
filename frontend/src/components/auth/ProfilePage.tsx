import { useState } from 'react'
import { ArrowLeft, Save, Lock } from 'lucide-react'
import { useAuthStore } from '../../stores/authStore'
import { updateProfile, changePassword } from '../../api/client'

export function ProfilePage() {
  const user = useAuthStore((s) => s.user)
  const login = useAuthStore((s) => s.login)
  const setAppView = useAuthStore((s) => s.setAppView)

  const [fullName, setFullName] = useState(user?.full_name || '')
  const [email, setEmail] = useState(user?.email || '')
  const [profileMsg, setProfileMsg] = useState<string | null>(null)
  const [profileErr, setProfileErr] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  const [currentPw, setCurrentPw] = useState('')
  const [newPw, setNewPw] = useState('')
  const [pwMsg, setPwMsg] = useState<string | null>(null)
  const [pwErr, setPwErr] = useState<string | null>(null)
  const [changingPw, setChangingPw] = useState(false)

  const handleProfileSave = async (e: React.FormEvent) => {
    e.preventDefault()
    setProfileErr(null); setProfileMsg(null); setSaving(true)
    try {
      const updated = await updateProfile(fullName, email)
      const access = localStorage.getItem('access_token') || ''
      const refresh = localStorage.getItem('refresh_token') || ''
      login({ ...user!, full_name: updated.full_name, email: updated.email }, access, refresh)
      setProfileMsg('Profile updated')
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail
      setProfileErr(msg || 'Update failed')
    } finally { setSaving(false) }
  }

  const handlePasswordChange = async (e: React.FormEvent) => {
    e.preventDefault()
    setPwErr(null); setPwMsg(null); setChangingPw(true)
    try {
      await changePassword(currentPw, newPw)
      setPwMsg('Password changed')
      setCurrentPw(''); setNewPw('')
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail
      setPwErr(msg || 'Password change failed')
    } finally { setChangingPw(false) }
  }

  return (
    <div style={{ maxWidth: 500, margin: '0 auto' }}>
      <button
        onClick={() => setAppView('main')}
        style={{ display: 'flex', alignItems: 'center', gap: 6, background: 'none', border: 'none', color: 'var(--accent-blue)', cursor: 'pointer', fontSize: 14, marginBottom: 24 }}
      >
        <ArrowLeft size={16} /> Back to Analyzer
      </button>

      <div className="glass-card" style={{ padding: 28, marginBottom: 20 }}>
        <h2 style={{ margin: '0 0 20px', fontSize: 18, color: 'var(--text-primary)' }}>Profile Settings</h2>

        {profileMsg && <div style={{ padding: '8px 12px', borderRadius: 8, background: 'rgba(34,197,94,0.15)', color: '#22c55e', fontSize: 13, marginBottom: 14 }}>{profileMsg}</div>}
        {profileErr && <div style={{ padding: '8px 12px', borderRadius: 8, background: 'rgba(239,68,68,0.15)', color: '#ef4444', fontSize: 13, marginBottom: 14 }}>{profileErr}</div>}

        <form onSubmit={handleProfileSave}>
          <div style={{ marginBottom: 14 }}>
            <label style={{ display: 'block', fontSize: 13, color: 'var(--text-secondary)', marginBottom: 6 }}>Full Name</label>
            <input type="text" value={fullName} onChange={(e) => setFullName(e.target.value)} required
              style={{ width: '100%', height: 40, borderRadius: 8, border: '1px solid var(--border-glass)', background: 'var(--bg-secondary)', color: 'var(--text-primary)', padding: '0 12px', fontSize: 14, boxSizing: 'border-box' }} />
          </div>
          <div style={{ marginBottom: 18 }}>
            <label style={{ display: 'block', fontSize: 13, color: 'var(--text-secondary)', marginBottom: 6 }}>Email</label>
            <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required
              style={{ width: '100%', height: 40, borderRadius: 8, border: '1px solid var(--border-glass)', background: 'var(--bg-secondary)', color: 'var(--text-primary)', padding: '0 12px', fontSize: 14, boxSizing: 'border-box' }} />
          </div>
          <button type="submit" className="btn-primary" disabled={saving}
            style={{ display: 'flex', alignItems: 'center', gap: 6, height: 38, borderRadius: 8, fontSize: 14, fontWeight: 600, cursor: saving ? 'wait' : 'pointer' }}>
            <Save size={15} /> {saving ? 'Saving...' : 'Save Profile'}
          </button>
        </form>
      </div>

      <div className="glass-card" style={{ padding: 28 }}>
        <h2 style={{ margin: '0 0 20px', fontSize: 18, color: 'var(--text-primary)' }}>Change Password</h2>

        {pwMsg && <div style={{ padding: '8px 12px', borderRadius: 8, background: 'rgba(34,197,94,0.15)', color: '#22c55e', fontSize: 13, marginBottom: 14 }}>{pwMsg}</div>}
        {pwErr && <div style={{ padding: '8px 12px', borderRadius: 8, background: 'rgba(239,68,68,0.15)', color: '#ef4444', fontSize: 13, marginBottom: 14 }}>{pwErr}</div>}

        <form onSubmit={handlePasswordChange}>
          <div style={{ marginBottom: 14 }}>
            <label style={{ display: 'block', fontSize: 13, color: 'var(--text-secondary)', marginBottom: 6 }}>Current Password</label>
            <input type="password" value={currentPw} onChange={(e) => setCurrentPw(e.target.value)} required
              style={{ width: '100%', height: 40, borderRadius: 8, border: '1px solid var(--border-glass)', background: 'var(--bg-secondary)', color: 'var(--text-primary)', padding: '0 12px', fontSize: 14, boxSizing: 'border-box' }} />
          </div>
          <div style={{ marginBottom: 18 }}>
            <label style={{ display: 'block', fontSize: 13, color: 'var(--text-secondary)', marginBottom: 6 }}>New Password</label>
            <input type="password" value={newPw} onChange={(e) => setNewPw(e.target.value)} required minLength={6}
              style={{ width: '100%', height: 40, borderRadius: 8, border: '1px solid var(--border-glass)', background: 'var(--bg-secondary)', color: 'var(--text-primary)', padding: '0 12px', fontSize: 14, boxSizing: 'border-box' }} />
          </div>
          <button type="submit" className="btn-secondary" disabled={changingPw}
            style={{ display: 'flex', alignItems: 'center', gap: 6, height: 38, borderRadius: 8, fontSize: 14, fontWeight: 600, cursor: changingPw ? 'wait' : 'pointer' }}>
            <Lock size={15} /> {changingPw ? 'Changing...' : 'Change Password'}
          </button>
        </form>
      </div>
    </div>
  )
}
