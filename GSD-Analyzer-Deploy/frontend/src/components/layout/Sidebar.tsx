import { useState, useEffect } from 'react'
import { searchGSDCodes, getGSDStatistics, getGSDCategories, getLearningStats } from '../../api/client'
import { Database, BookOpen, BarChart3, Clock, Calculator } from 'lucide-react'
import type { GSDCode, GSDStatistics, LearningStats } from '../../api/types'
import { useAuthStore } from '../../stores/authStore'
import { HistoryPanel } from '../HistoryPanel'

export function Sidebar() {
  const setAppView = useAuthStore((s) => s.setAppView)
  const appView = useAuthStore((s) => s.appView)
  const [gsdStats, setGsdStats] = useState<GSDStatistics | null>(null)
  const [learnStats, setLearnStats] = useState<LearningStats | null>(null)
  const [searchQuery, setSearchQuery] = useState('')
  const [searchResults, setSearchResults] = useState<GSDCode[]>([])
  const [categories, setCategories] = useState<string[]>([])
  const [selectedCategory, setSelectedCategory] = useState('All')

  useEffect(() => {
    getGSDStatistics().then(setGsdStats).catch(() => {})
    getGSDCategories().then(setCategories).catch(() => {})
    getLearningStats().then(setLearnStats).catch(() => {})
  }, [])

  useEffect(() => {
    if (searchQuery || selectedCategory !== 'All') {
      searchGSDCodes(searchQuery, selectedCategory === 'All' ? undefined : selectedCategory)
        .then(setSearchResults)
        .catch(() => {})
    } else {
      setSearchResults([])
    }
  }, [searchQuery, selectedCategory])

  return (
    <aside className="glass-sidebar" style={{
      width: 300,
      minHeight: '100vh',
      padding: '24px 16px',
      overflowY: 'auto',
      flexShrink: 0,
    }}>
      {/* Learning Stats */}
      {learnStats && (
        <div style={{ marginBottom: 24 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12 }}>
            <BookOpen size={14} color="var(--accent-purple)" />
            <h4 style={{ fontSize: 13, color: 'var(--text-secondary)', margin: 0, textTransform: 'uppercase', letterSpacing: '0.05em' }}>Learning</h4>
          </div>
          <div style={{ display: 'flex', gap: 12 }}>
            <div className="glass-card" style={{ flex: 1, padding: 12, textAlign: 'center' }}>
              <div style={{ fontSize: 20, fontWeight: 700, color: 'var(--accent-purple)' }}>{learnStats.total_corrections}</div>
              <div style={{ fontSize: 11, color: 'var(--text-secondary)' }}>Corrections</div>
            </div>
            <div className="glass-card" style={{ flex: 1, padding: 12, textAlign: 'center' }}>
              <div style={{ fontSize: 20, fontWeight: 700, color: 'var(--accent-cyan)' }}>{learnStats.unique_videos}</div>
              <div style={{ fontSize: 11, color: 'var(--text-secondary)' }}>Videos</div>
            </div>
          </div>
        </div>
      )}

      <div style={{ height: 1, background: 'var(--border-glass)', marginBottom: 20 }} />

      {/* GSD Database */}
      <div style={{ marginBottom: 24 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12 }}>
          <Database size={14} color="var(--accent-green)" />
          <h4 style={{ fontSize: 13, color: 'var(--text-secondary)', margin: 0, textTransform: 'uppercase', letterSpacing: '0.05em' }}>GSD Database</h4>
        </div>

        {gsdStats && (
          <div style={{ display: 'flex', gap: 12, marginBottom: 12 }}>
            <div className="glass-card" style={{ flex: 1, padding: 12, textAlign: 'center' }}>
              <div style={{ fontSize: 20, fontWeight: 700, color: 'var(--accent-green)' }}>{gsdStats.total_codes}</div>
              <div style={{ fontSize: 11, color: 'var(--text-secondary)' }}>Codes</div>
            </div>
            <div className="glass-card" style={{ flex: 1, padding: 12, textAlign: 'center' }}>
              <div style={{ fontSize: 20, fontWeight: 700, color: 'var(--accent-blue)' }}>{gsdStats.categories}</div>
              <div style={{ fontSize: 11, color: 'var(--text-secondary)' }}>Categories</div>
            </div>
          </div>
        )}

        <input
          type="text"
          placeholder="Search codes..."
          value={searchQuery}
          onChange={(e) => setSearchQuery(e.target.value)}
          style={{ marginBottom: 8 }}
        />
        <select
          value={selectedCategory}
          onChange={(e) => setSelectedCategory(e.target.value)}
          style={{ marginBottom: 8 }}
        >
          <option value="All">All Categories</option>
          {categories.map((c) => (
            <option key={c} value={c}>{c}</option>
          ))}
        </select>

        {searchResults.length > 0 && (
          <div style={{ maxHeight: 200, overflowY: 'auto', fontSize: 12 }}>
            {searchResults.slice(0, 20).map((code) => (
              <div key={code.code} style={{ padding: '6px 0', borderBottom: '1px solid rgba(255,255,255,0.03)' }}>
                <span style={{ fontWeight: 600, color: 'var(--accent-blue)' }}>{code.code}</span>
                <span style={{ color: 'var(--text-secondary)', marginLeft: 6 }}>{code.description}</span>
                <span style={{ color: 'var(--accent-orange)', marginLeft: 6 }}>{code.time_tmu} TMU</span>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* History */}
      <div style={{ marginBottom: 24 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12 }}>
          <Clock size={14} color="var(--accent-cyan)" />
          <h4 style={{ fontSize: 13, color: 'var(--text-secondary)', margin: 0, textTransform: 'uppercase', letterSpacing: '0.05em' }}>History</h4>
        </div>
        <HistoryPanel />
      </div>

      {/* TMU Prediction */}
      <div style={{ marginBottom: 24 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12 }}>
          <Calculator size={14} color="var(--accent-orange)" />
          <h4 style={{ fontSize: 13, color: 'var(--text-secondary)', margin: 0, textTransform: 'uppercase', letterSpacing: '0.05em' }}>TMU Prediction</h4>
        </div>
        <button
          onClick={() => setAppView(appView === 'tmu-prediction' ? 'main' : 'tmu-prediction')}
          className="glass-card"
          style={{
            width: '100%', padding: '10px 12px', cursor: 'pointer', textAlign: 'left',
            border: appView === 'tmu-prediction' ? '1px solid var(--accent-orange)' : '1px solid transparent',
            fontSize: 12, color: 'var(--text-secondary)', lineHeight: 1.5,
            background: appView === 'tmu-prediction' ? 'rgba(251,191,36,0.08)' : undefined,
          }}
        >
          Predict TMU for different pair pack sizes using AI
        </button>
      </div>

      <div style={{ height: 1, background: 'var(--border-glass)', marginBottom: 20 }} />

      {/* Accuracy Info */}
      <div style={{ marginBottom: 24 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12 }}>
          <BarChart3 size={14} color="var(--accent-orange)" />
          <h4 style={{ fontSize: 13, color: 'var(--text-secondary)', margin: 0, textTransform: 'uppercase', letterSpacing: '0.05em' }}>Accuracy</h4>
        </div>
        <div style={{ fontSize: 12, color: 'var(--text-secondary)', lineHeight: 1.6 }}>
          <div>Movement detection: <span style={{ color: 'var(--accent-green)' }}>90-98%</span></div>
          <div>Category matching: <span style={{ color: 'var(--accent-orange)' }}>75-90%</span></div>
          <div>Exact GSD code: <span style={{ color: 'var(--accent-red)' }}>50-70%</span></div>
          <div style={{ marginTop: 8, fontStyle: 'italic', color: 'var(--text-secondary)' }}>Human review recommended</div>
        </div>
      </div>
    </aside>
  )
}
