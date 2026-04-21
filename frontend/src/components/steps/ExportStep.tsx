import { useState } from 'react'
import { useAnalysisStore } from '../../stores/analysisStore'
import { downloadExport, generatePdf } from '../../api/client'
import { GlassCard } from '../common/GlassCard'
import { FileJson, FileSpreadsheet, FileText, Loader, Download } from 'lucide-react'

function downloadBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
}

export function ExportStep() {
  const [downloading, setDownloading] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  const sessionId = useAnalysisStore((s) => s.sessionId)
  const isGeneratingPdf = useAnalysisStore((s) => s.isGeneratingPdf)
  const setIsGeneratingPdf = useAnalysisStore((s) => s.setIsGeneratingPdf)

  const handleExport = async (format: string, ext: string) => {
    if (!sessionId) return
    setError(null)
    setDownloading(format)

    try {
      const blob = await downloadExport(sessionId, format)
      const timestamp = new Date().toISOString().slice(0, 19).replace(/[:-]/g, '')
      downloadBlob(blob, `gsd_analysis_${timestamp}.${ext}`)
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : `Export ${format} failed`)
    } finally {
      setDownloading(null)
    }
  }

  const handlePdf = async () => {
    if (!sessionId) return
    setError(null)
    setIsGeneratingPdf(true)

    try {
      const blob = await generatePdf(sessionId)
      const timestamp = new Date().toISOString().slice(0, 19).replace(/[:-]/g, '')
      downloadBlob(blob, `gsd_report_${timestamp}.pdf`)
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'PDF generation failed')
    } finally {
      setIsGeneratingPdf(false)
    }
  }

  const exports = [
    { format: 'json', ext: 'json', label: 'JSON', desc: 'Raw analysis data', icon: FileJson, color: 'var(--accent-green)' },
    { format: 'csv', ext: 'csv', label: 'CSV', desc: 'Spreadsheet compatible', icon: FileText, color: 'var(--accent-blue)' },
    { format: 'excel', ext: 'xlsx', label: 'Excel', desc: 'Full workbook with summary', icon: FileSpreadsheet, color: 'var(--accent-purple)' },
  ]

  return (
    <div>
      <GlassCard>
        <h2 style={{ margin: '0 0 8px', fontSize: 20, fontWeight: 600 }}>Export Results</h2>
        <p style={{ margin: '0 0 24px', color: 'var(--text-secondary)', fontSize: 14 }}>
          Download analysis data in various formats
        </p>

        {/* Data exports */}
        <h3 style={{ fontSize: 15, fontWeight: 600, marginBottom: 12 }}>Data Exports</h3>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 12, marginBottom: 32 }}>
          {exports.map(({ format, ext, label, desc, icon: Icon, color }) => (
            <button
              key={format}
              className="glass-card"
              onClick={() => handleExport(format, ext)}
              disabled={downloading === format}
              style={{
                cursor: 'pointer',
                textAlign: 'center',
                padding: '24px 16px',
                border: '1px solid var(--border-glass)',
              }}
            >
              {downloading === format ? (
                <Loader size={32} style={{ marginBottom: 12, color, animation: 'spin 1s linear infinite' }} />
              ) : (
                <Icon size={32} style={{ marginBottom: 12, color }} />
              )}
              <div style={{ fontWeight: 600, fontSize: 16, marginBottom: 4 }}>{label}</div>
              <div style={{ fontSize: 12, color: 'var(--text-secondary)' }}>{desc}</div>
            </button>
          ))}
        </div>

        {/* PDF Report */}
        <div style={{ borderTop: '1px solid var(--border-glass)', paddingTop: 24 }}>
          <h3 style={{ fontSize: 15, fontWeight: 600, marginBottom: 12 }}>PDF Report</h3>
          <div style={{ display: 'flex', gap: 24, alignItems: 'flex-start' }}>
            <div style={{ flex: 1 }}>
              <div style={{ fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.8 }}>
                Generate a comprehensive PDF report including:
                <ul style={{ margin: '8px 0', paddingLeft: 20 }}>
                  <li>Analysis summary and key metrics</li>
                  <li>Efficiency analysis with time comparisons</li>
                  <li>Detailed movement breakdown</li>
                  <li>Highlighted inefficient movements</li>
                </ul>
              </div>
            </div>
            <button
              className="btn-primary"
              onClick={handlePdf}
              disabled={isGeneratingPdf}
              style={{ display: 'flex', alignItems: 'center', gap: 8, whiteSpace: 'nowrap' }}
            >
              {isGeneratingPdf ? (
                <Loader size={16} style={{ animation: 'spin 1s linear infinite' }} />
              ) : (
                <Download size={16} />
              )}
              {isGeneratingPdf ? 'Generating...' : 'Generate PDF'}
            </button>
          </div>
        </div>

        {error && (
          <div style={{ marginTop: 16, padding: 12, background: 'rgba(239,68,68,0.1)', borderRadius: 10, color: 'var(--accent-red)', fontSize: 13 }}>
            {error}
          </div>
        )}
      </GlassCard>
    </div>
  )
}
