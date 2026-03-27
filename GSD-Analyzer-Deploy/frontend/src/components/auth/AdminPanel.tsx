import { useState, useEffect } from 'react'
import { ArrowLeft, Shield } from 'lucide-react'
import { useAuthStore } from '../../stores/authStore'
import { listUsers, adminUpdateUser } from '../../api/client'
import type { User } from '../../api/types'

export function AdminPanel() {
  const [users, setUsers] = useState<User[]>([])
  const [loading, setLoading] = useState(true)
  const setAppView = useAuthStore((s) => s.setAppView)
  const currentUser = useAuthStore((s) => s.user)

  useEffect(() => {
    loadUsers()
  }, [])

  const loadUsers = async () => {
    setLoading(true)
    try {
      const data = await listUsers()
      setUsers(data)
    } catch {
      // ignore
    } finally { setLoading(false) }
  }

  const handleRoleChange = async (userId: number, role: string) => {
    try {
      await adminUpdateUser(userId, { role })
      setUsers(users.map(u => u.id === userId ? { ...u, role: role as User['role'] } : u))
    } catch {
      // ignore
    }
  }

  const handleToggleActive = async (userId: number, active: boolean) => {
    try {
      await adminUpdateUser(userId, { is_active: active })
      setUsers(users.map(u => u.id === userId ? { ...u, is_active: active } : u))
    } catch {
      // ignore
    }
  }

  return (
    <div style={{ maxWidth: 700, margin: '0 auto' }}>
      <button
        onClick={() => setAppView('main')}
        style={{ display: 'flex', alignItems: 'center', gap: 6, background: 'none', border: 'none', color: 'var(--accent-blue)', cursor: 'pointer', fontSize: 14, marginBottom: 24 }}
      >
        <ArrowLeft size={16} /> Back to Analyzer
      </button>

      <div className="glass-card" style={{ padding: 28 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 24 }}>
          <Shield size={22} style={{ color: 'var(--accent-purple)' }} />
          <h2 style={{ margin: 0, fontSize: 18, color: 'var(--text-primary)' }}>User Management</h2>
        </div>

        {loading ? (
          <p style={{ color: 'var(--text-secondary)', textAlign: 'center', padding: 20 }}>Loading users...</p>
        ) : (
          <table style={{ width: '100%', borderCollapse: 'collapse' }}>
            <thead>
              <tr style={{ borderBottom: '1px solid var(--border-glass)' }}>
                {['Name', 'Email', 'Role', 'Status', 'Actions'].map(h => (
                  <th key={h} style={{ padding: '8px 10px', textAlign: 'left', fontSize: 12, color: 'var(--text-muted)', fontWeight: 600 }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {users.map(u => (
                <tr key={u.id} style={{ borderBottom: '1px solid var(--border-glass)' }}>
                  <td style={{ padding: '10px', fontSize: 13, color: 'var(--text-primary)' }}>
                    {u.full_name}
                    {u.id === currentUser?.id && <span style={{ fontSize: 11, color: 'var(--text-muted)', marginLeft: 6 }}>(you)</span>}
                  </td>
                  <td style={{ padding: '10px', fontSize: 13, color: 'var(--text-secondary)' }}>{u.email}</td>
                  <td style={{ padding: '10px' }}>
                    <select
                      value={u.role}
                      onChange={(e) => handleRoleChange(u.id, e.target.value)}
                      disabled={u.id === currentUser?.id}
                      style={{ padding: '4px 8px', borderRadius: 6, border: '1px solid var(--border-glass)', background: 'var(--bg-secondary)', color: 'var(--text-primary)', fontSize: 12 }}
                    >
                      <option value="admin">Admin</option>
                      <option value="analyst">Analyst</option>
                      <option value="viewer">Viewer</option>
                    </select>
                  </td>
                  <td style={{ padding: '10px' }}>
                    <span style={{
                      padding: '2px 8px', borderRadius: 10, fontSize: 11, fontWeight: 600,
                      background: u.is_active ? 'rgba(34,197,94,0.15)' : 'rgba(239,68,68,0.15)',
                      color: u.is_active ? '#22c55e' : '#ef4444',
                    }}>
                      {u.is_active ? 'Active' : 'Inactive'}
                    </span>
                  </td>
                  <td style={{ padding: '10px' }}>
                    {u.id !== currentUser?.id && (
                      <button
                        onClick={() => handleToggleActive(u.id, !u.is_active)}
                        style={{
                          padding: '4px 10px', borderRadius: 6, border: '1px solid var(--border-glass)',
                          background: 'transparent', cursor: 'pointer', fontSize: 12,
                          color: u.is_active ? '#ef4444' : '#22c55e',
                        }}
                      >
                        {u.is_active ? 'Deactivate' : 'Activate'}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  )
}
