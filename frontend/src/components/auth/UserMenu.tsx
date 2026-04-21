import { useState, useRef, useEffect } from 'react'
import { User, LogOut, Shield, ChevronDown } from 'lucide-react'
import { useAuthStore } from '../../stores/authStore'

export function UserMenu() {
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)
  const user = useAuthStore((s) => s.user)
  const logout = useAuthStore((s) => s.logout)
  const setAppView = useAuthStore((s) => s.setAppView)

  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', handler)
    return () => document.removeEventListener('mousedown', handler)
  }, [])

  if (!user) return null

  const initial = user.full_name?.charAt(0)?.toUpperCase() || 'U'
  const roleBadge: Record<string, { bg: string; color: string }> = {
    admin: { bg: 'rgba(239,68,68,0.15)', color: '#ef4444' },
    analyst: { bg: 'rgba(59,130,246,0.15)', color: '#3b82f6' },
    viewer: { bg: 'rgba(156,163,175,0.15)', color: '#9ca3af' },
  }
  const badge = roleBadge[user.role] || roleBadge.viewer

  return (
    <div ref={ref} style={{ position: 'relative' }}>
      <button
        onClick={() => setOpen(!open)}
        style={{
          display: 'flex', alignItems: 'center', gap: 8, padding: '6px 12px',
          borderRadius: 10, border: '1px solid var(--border-glass)',
          background: 'var(--bg-secondary)', cursor: 'pointer', color: 'var(--text-primary)',
        }}
      >
        <div style={{
          width: 30, height: 30, borderRadius: '50%',
          background: 'linear-gradient(135deg, var(--accent-blue), var(--accent-purple))',
          display: 'flex', alignItems: 'center', justifyContent: 'center',
          fontSize: 14, fontWeight: 700, color: '#fff',
        }}>
          {initial}
        </div>
        <div style={{ textAlign: 'left' }}>
          <div style={{ fontSize: 13, fontWeight: 600 }}>{user.full_name}</div>
          <div style={{ fontSize: 11, color: badge.color }}>{user.role}</div>
        </div>
        <ChevronDown size={14} style={{ color: 'var(--text-muted)' }} />
      </button>

      {open && (
        <div style={{
          position: 'absolute', top: '100%', right: 0, marginTop: 6, width: 200,
          borderRadius: 12, border: '1px solid var(--border-glass)',
          background: 'var(--bg-card)', backdropFilter: 'blur(20px)',
          padding: 6, zIndex: 100,
        }}>
          <MenuItem icon={<User size={15} />} label="Profile" onClick={() => { setAppView('profile'); setOpen(false) }} />
          {user.role === 'admin' && (
            <MenuItem icon={<Shield size={15} />} label="Admin Panel" onClick={() => { setAppView('admin'); setOpen(false) }} />
          )}
          <div style={{ height: 1, background: 'var(--border-glass)', margin: '4px 0' }} />
          <MenuItem icon={<LogOut size={15} />} label="Sign Out" onClick={() => { logout(); setOpen(false) }} danger />
        </div>
      )}
    </div>
  )
}

function MenuItem({ icon, label, onClick, danger }: { icon: React.ReactNode; label: string; onClick: () => void; danger?: boolean }) {
  return (
    <button
      onClick={onClick}
      style={{
        display: 'flex', alignItems: 'center', gap: 10, width: '100%',
        padding: '8px 12px', borderRadius: 8, border: 'none',
        background: 'transparent', cursor: 'pointer', fontSize: 13,
        color: danger ? '#ef4444' : 'var(--text-primary)',
      }}
      onMouseEnter={(e) => (e.currentTarget.style.background = 'var(--bg-secondary)')}
      onMouseLeave={(e) => (e.currentTarget.style.background = 'transparent')}
    >
      {icon}
      {label}
    </button>
  )
}
