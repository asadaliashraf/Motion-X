import { useState, useRef } from 'react'
import { predictTMU } from '../api/client'
import type { TMUPredictionResponse, ExtractedReport } from '../api/types'
import { GlassCard } from './common/GlassCard'
import { Upload, Brain, Loader, FileText, ChevronDown, ChevronRight, ArrowLeft } from 'lucide-react'
import { useAuthStore } from '../stores/authStore'

export function TMUPrediction() {
  const setAppView = useAuthStore((s) => s.setAppView)
  const [files, setFiles] = useState<File[]>([])
  const [targetPack, setTargetPack] = useState<number>(0)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [result, setResult] = useState<TMUPredictionResponse | null>(null)
  const [showSources, setShowSources] = useState(false)
  const fileInputRef = useRef<HTMLInputElement>(null)

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files) {
      setFiles(Array.from(e.target.files))
      setError(null)
    }
  }

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault()
    const dropped = Array.from(e.dataTransfer.files).filter(f => f.name.toLowerCase().endsWith('.pdf'))
    if (dropped.length > 0) {
      setFiles(prev => [...prev, ...dropped])
      setError(null)
    }
  }

  const removeFile = (idx: number) => {
    setFiles(prev => prev.filter((_, i) => i !== idx))
  }

  const handlePredict = async () => {
    if (files.length === 0) {
      setError('Please upload at least one GSD analysis PDF')
      return
    }
    if (!targetPack || targetPack < 1) {
      setError('Please enter a valid target pair pack size')
      return
    }

    setLoading(true)
    setError(null)
    setResult(null)

    try {
      const res = await predictTMU(files, targetPack)
      setResult(res)
    } catch (e: unknown) {
      if (e && typeof e === 'object' && 'response' in e) {
        const axiosErr = e as { response?: { data?: { detail?: string } } }
        setError(axiosErr.response?.data?.detail || 'Prediction failed')
      } else {
        setError(e instanceof Error ? e.message : 'Prediction failed')
      }
    } finally {
      setLoading(false)
    }
  }

  const handleReset = () => {
    setFiles([])
    setTargetPack(0)
    setResult(null)
    setError(null)
    setShowSources(false)
  }

  return (
    <div style={{ maxWidth: 960, margin: '0 auto' }}>
      {/* Header */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 24 }}>
        <button
          onClick={() => setAppView('main')}
          style={{
            background: 'none', border: 'none', cursor: 'pointer',
            color: 'var(--text-secondary)', display: 'flex', alignItems: 'center', padding: 4,
          }}
        >
          <ArrowLeft size={20} />
        </button>
        <h1 style={{ margin: 0, fontSize: 24, fontWeight: 600 }}>TMU Prediction</h1>
      </div>

      {!result ? (
        <>
          {/* Upload Section */}
          <GlassCard>
            <h2 style={{ margin: '0 0 8px', fontSize: 18, fontWeight: 600 }}>Upload GSD Reports</h2>
            <p style={{ margin: '0 0 16px', color: 'var(--text-secondary)', fontSize: 13 }}>
              Upload GSD analysis PDF files for different pair pack sizes of the same operation.
              The AI will analyze the patterns and predict TMU for your target pack size.
            </p>

            {/* Drop zone */}
            <div
              onDrop={handleDrop}
              onDragOver={e => e.preventDefault()}
              onClick={() => fileInputRef.current?.click()}
              style={{
                border: '2px dashed var(--border)',
                borderRadius: 12,
                padding: '32px 24px',
                textAlign: 'center',
                cursor: 'pointer',
                transition: 'border-color 0.2s',
                marginBottom: 16,
              }}
            >
              <Upload size={32} color="var(--text-secondary)" style={{ marginBottom: 8 }} />
              <p style={{ margin: '0 0 4px', color: 'var(--text-primary)', fontSize: 14 }}>
                Click or drag PDF files here
              </p>
              <p style={{ margin: 0, color: 'var(--text-secondary)', fontSize: 12 }}>
                Accepts GSD Operation PDFs (.pdf)
              </p>
              <input
                ref={fileInputRef}
                type="file"
                accept=".pdf"
                multiple
                onChange={handleFileChange}
                style={{ display: 'none' }}
              />
            </div>

            {/* File list */}
            {files.length > 0 && (
              <div style={{ marginBottom: 16 }}>
                {files.map((f, i) => (
                  <div
                    key={i}
                    style={{
                      display: 'flex', alignItems: 'center', gap: 8,
                      padding: '8px 12px', background: 'rgba(255,255,255,0.05)',
                      borderRadius: 8, marginBottom: 6,
                    }}
                  >
                    <FileText size={16} color="var(--accent-blue)" />
                    <span style={{ flex: 1, fontSize: 13 }}>{f.name}</span>
                    <span style={{ fontSize: 12, color: 'var(--text-secondary)' }}>
                      {(f.size / 1024).toFixed(0)} KB
                    </span>
                    <button
                      onClick={(e) => { e.stopPropagation(); removeFile(i) }}
                      style={{
                        background: 'none', border: 'none', cursor: 'pointer',
                        color: 'var(--accent-red)', fontSize: 16, padding: '0 4px',
                      }}
                    >
                      x
                    </button>
                  </div>
                ))}
              </div>
            )}
          </GlassCard>

          {/* Target Pack Size */}
          <GlassCard>
            <h2 style={{ margin: '0 0 8px', fontSize: 18, fontWeight: 600 }}>Target Pair Pack</h2>
            <p style={{ margin: '0 0 16px', color: 'var(--text-secondary)', fontSize: 13 }}>
              Enter the pair pack size you want to predict TMU for.
            </p>
            <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 16 }}>
              <input
                type="number"
                min={1}
                max={50}
                value={targetPack || ''}
                onChange={e => setTargetPack(parseInt(e.target.value) || 0)}
                placeholder="e.g., 6"
                style={{
                  width: 120, padding: '10px 14px', borderRadius: 8,
                  border: '1px solid var(--border)', background: 'var(--bg-secondary)',
                  color: 'var(--text-primary)', fontSize: 16, textAlign: 'center',
                }}
              />
              <span style={{ color: 'var(--text-secondary)', fontSize: 14 }}>pair pack (PP)</span>
            </div>

            <button
              className="btn-primary"
              onClick={handlePredict}
              disabled={loading || files.length === 0 || !targetPack}
              style={{ display: 'flex', alignItems: 'center', gap: 8 }}
            >
              {loading ? (
                <Loader size={16} style={{ animation: 'spin 1s linear infinite' }} />
              ) : (
                <Brain size={16} />
              )}
              {loading ? 'Analyzing PDFs & Predicting...' : 'Predict TMU'}
            </button>

            {error && (
              <div style={{
                marginTop: 16, padding: 12, background: 'rgba(239,68,68,0.1)',
                borderRadius: 10, color: 'var(--accent-red)', fontSize: 13,
              }}>
                {error}
              </div>
            )}
          </GlassCard>
        </>
      ) : (
        <>
          {/* Results */}
          <GlassCard>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
              <div>
                <h2 style={{ margin: '0 0 4px', fontSize: 18, fontWeight: 600 }}>
                  Prediction Results
                </h2>
                <p style={{ margin: 0, color: 'var(--text-secondary)', fontSize: 13 }}>
                  {result.operation_title} - {result.target_pair_pack}PP
                </p>
              </div>
              <button
                className="btn-primary"
                onClick={handleReset}
                style={{ fontSize: 13, padding: '8px 16px' }}
              >
                New Prediction
              </button>
            </div>

            {/* Summary cards */}
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: 12, marginBottom: 20 }}>
              <SummaryCard label="Target Pack Size" value={`${result.target_pair_pack}PP`} color="var(--accent-blue)" />
              <SummaryCard label="Total TMU" value={result.total_predicted_tmu.toFixed(1)} color="var(--accent-green)" />
              <SummaryCard label="Time (seconds)" value={result.total_predicted_seconds.toFixed(2)} color="var(--accent-orange)" />
              <SummaryCard label="Motions" value={String(result.predicted_motions.length)} color="var(--accent-purple, #a78bfa)" />
            </div>

            {result.confidence_notes && (
              <div style={{
                padding: 12, background: 'rgba(59,130,246,0.1)',
                borderRadius: 10, color: 'var(--accent-blue)', fontSize: 13, marginBottom: 16,
              }}>
                {result.confidence_notes}
              </div>
            )}
          </GlassCard>

          {/* Predicted Bill of Labour */}
          <GlassCard>
            <h3 style={{ margin: '0 0 16px', fontSize: 16, fontWeight: 600 }}>
              Predicted Bill of Labour ({result.target_pair_pack}PP)
            </h3>
            <div style={{ overflowX: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
                <thead>
                  <tr style={{ borderBottom: '2px solid var(--border)' }}>
                    <th style={thStyle}>#</th>
                    <th style={thStyle}>Code</th>
                    <th style={{ ...thStyle, textAlign: 'left' }}>Description</th>
                    <th style={thStyle}>Freq</th>
                    <th style={thStyle}>TMU/Freq</th>
                    <th style={thStyle}>Total TMU</th>
                    <th style={{ ...thStyle, textAlign: 'left' }}>Reasoning</th>
                  </tr>
                </thead>
                <tbody>
                  {result.predicted_motions.map((m, i) => (
                    <tr
                      key={i}
                      style={{
                        borderBottom: '1px solid var(--border)',
                        background: m.freq_changed ? 'rgba(251,191,36,0.08)' : 'transparent',
                      }}
                    >
                      <td style={tdStyle}>{m.ln}</td>
                      <td style={tdStyle}>
                        <span style={{
                          fontFamily: 'monospace', fontWeight: 600,
                          color: m.freq_changed ? 'var(--accent-orange)' : 'var(--text-primary)',
                        }}>
                          {m.code}
                        </span>
                      </td>
                      <td style={{ ...tdStyle, textAlign: 'left' }}>{m.title}</td>
                      <td style={{
                        ...tdStyle,
                        fontWeight: m.freq_changed ? 700 : 400,
                        color: m.freq_changed ? 'var(--accent-orange)' : 'var(--text-primary)',
                      }}>
                        {m.predicted_freq}
                        {m.freq_changed && ' *'}
                      </td>
                      <td style={tdStyle}>{m.manual_tmu_per_freq.toFixed(1)}</td>
                      <td style={{ ...tdStyle, fontWeight: 600 }}>{m.total_manual_tmu.toFixed(1)}</td>
                      <td style={{ ...tdStyle, textAlign: 'left', fontSize: 12, color: 'var(--text-secondary)' }}>
                        {m.reasoning}
                      </td>
                    </tr>
                  ))}
                  <tr style={{ borderTop: '2px solid var(--border)', fontWeight: 700 }}>
                    <td colSpan={5} style={{ ...tdStyle, textAlign: 'right' }}>Total</td>
                    <td style={tdStyle}>{result.total_predicted_tmu.toFixed(1)}</td>
                    <td style={tdStyle}></td>
                  </tr>
                </tbody>
              </table>
            </div>
            <p style={{ margin: '12px 0 0', fontSize: 12, color: 'var(--text-secondary)' }}>
              * Rows highlighted in orange indicate frequencies that changed from the source data.
            </p>
          </GlassCard>

          {/* Source Reports (collapsible) */}
          <GlassCard>
            <button
              onClick={() => setShowSources(!showSources)}
              style={{
                display: 'flex', alignItems: 'center', gap: 8, width: '100%',
                background: 'none', border: 'none', cursor: 'pointer',
                color: 'var(--text-primary)', fontSize: 16, fontWeight: 600, padding: 0,
              }}
            >
              {showSources ? <ChevronDown size={18} /> : <ChevronRight size={18} />}
              Source Reports ({result.source_reports.length} files)
            </button>

            {showSources && result.source_reports.map((report, ri) => (
              <SourceReportTable key={ri} report={report} />
            ))}
          </GlassCard>
        </>
      )}
    </div>
  )
}

function SummaryCard({ label, value, color }: { label: string; value: string; color: string }) {
  return (
    <div style={{
      padding: '16px', borderRadius: 12,
      background: 'rgba(255,255,255,0.03)', border: '1px solid var(--border)',
    }}>
      <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginBottom: 4 }}>{label}</div>
      <div style={{ fontSize: 22, fontWeight: 700, color }}>{value}</div>
    </div>
  )
}

function SourceReportTable({ report }: { report: ExtractedReport }) {
  return (
    <div style={{ marginTop: 16 }}>
      <h4 style={{ margin: '0 0 4px', fontSize: 14, fontWeight: 600 }}>
        {report.operation_code} - {report.pair_pack_size}PP
      </h4>
      <p style={{ margin: '0 0 8px', color: 'var(--text-secondary)', fontSize: 12 }}>
        {report.operation_title} | {report.description} | Total: {report.total_manual_tmu} TMU
      </p>
      <div style={{ overflowX: 'auto' }}>
        <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 12 }}>
          <thead>
            <tr style={{ borderBottom: '1px solid var(--border)' }}>
              <th style={thStyle}>#</th>
              <th style={thStyle}>Code</th>
              <th style={{ ...thStyle, textAlign: 'left' }}>Title</th>
              <th style={thStyle}>Freq</th>
              <th style={thStyle}>TMU</th>
            </tr>
          </thead>
          <tbody>
            {report.motions.map((m, i) => (
              <tr key={i} style={{ borderBottom: '1px solid var(--border)' }}>
                <td style={tdStyle}>{m.ln}</td>
                <td style={{ ...tdStyle, fontFamily: 'monospace' }}>{m.code}</td>
                <td style={{ ...tdStyle, textAlign: 'left' }}>{m.title}</td>
                <td style={tdStyle}>{m.freq}</td>
                <td style={tdStyle}>{m.manual_tmu}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

const thStyle: React.CSSProperties = {
  padding: '8px 10px',
  textAlign: 'center',
  fontSize: 12,
  fontWeight: 600,
  color: 'var(--text-secondary)',
}

const tdStyle: React.CSSProperties = {
  padding: '8px 10px',
  textAlign: 'center',
}
