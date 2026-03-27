import { useState, useCallback } from 'react'
import { motion } from 'framer-motion'
import { useAnalysisStore } from '../../stores/analysisStore'
import { useAuthStore } from '../../stores/authStore'
import { createSession, uploadVideo } from '../../api/client'
import { MetricCard } from '../common/MetricCard'
import { GlassCard } from '../common/GlassCard'
import { Upload, Clock, Monitor, Zap, Layers, EyeOff } from 'lucide-react'

export function UploadStep() {
  const [dragOver, setDragOver] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const user = useAuthStore((s) => s.user)
  const isViewer = user?.role === 'viewer'

  const sessionId = useAnalysisStore((s) => s.sessionId)
  const setSessionId = useAnalysisStore((s) => s.setSessionId)
  const videoFile = useAnalysisStore((s) => s.videoFile)
  const setVideoFile = useAnalysisStore((s) => s.setVideoFile)
  const setVideoMetadata = useAnalysisStore((s) => s.setVideoMetadata)
  const setVideoUrl = useAnalysisStore((s) => s.setVideoUrl)
  const advanceStep = useAnalysisStore((s) => s.advanceStep)
  const videoMetadata = useAnalysisStore((s) => s.videoMetadata)

  const handleUpload = useCallback(async (file: File) => {
    setError(null)
    setUploading(true)

    try {
      // Create session if needed
      let sid = sessionId
      if (!sid) {
        sid = await createSession()
        setSessionId(sid)
      }

      setVideoFile(file)
      setVideoUrl(URL.createObjectURL(file))

      // Upload to backend
      const result = await uploadVideo(file, sid)
      setVideoMetadata(result.metadata)
      advanceStep()
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Upload failed')
    } finally {
      setUploading(false)
    }
  }, [sessionId, setSessionId, setVideoFile, setVideoUrl, setVideoMetadata, advanceStep])

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault()
    setDragOver(false)
    const file = e.dataTransfer.files[0]
    if (file && file.type.startsWith('video/')) {
      handleUpload(file)
    }
  }, [handleUpload])

  const handleFileInput = useCallback((e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (file) handleUpload(file)
  }, [handleUpload])

  return (
    <div>
      <GlassCard>
        <h2 style={{ margin: '0 0 8px', fontSize: 20, fontWeight: 600 }}>Upload Video</h2>
        <p style={{ margin: '0 0 24px', color: 'var(--text-secondary)', fontSize: 14 }}>
          Upload a video of the packing operation for analysis
        </p>

        {!videoFile ? (
          isViewer ? (
            <div style={{ textAlign: 'center', padding: 48, color: 'var(--text-secondary)' }}>
              <EyeOff size={48} style={{ marginBottom: 16, opacity: 0.4 }} />
              <div style={{ fontSize: 16, fontWeight: 500, marginBottom: 8 }}>Viewer Access</div>
              <div style={{ fontSize: 13 }}>You have read-only access. Contact an admin to upgrade your role.</div>
            </div>
          ) : (
          <div
            className={`dropzone ${dragOver ? 'drag-over' : ''}`}
            onDragOver={(e) => { e.preventDefault(); setDragOver(true) }}
            onDragLeave={() => setDragOver(false)}
            onDrop={handleDrop}
            onClick={() => document.getElementById('video-input')?.click()}
          >
            <input
              id="video-input"
              type="file"
              accept="video/*"
              onChange={handleFileInput}
              style={{ display: 'none' }}
            />
            <motion.div
              animate={{ y: dragOver ? -5 : 0 }}
              transition={{ type: 'spring' }}
            >
              <Upload size={48} color="var(--accent-blue)" style={{ marginBottom: 16 }} />
              <div style={{ fontSize: 16, fontWeight: 500, marginBottom: 8 }}>
                {uploading ? 'Uploading...' : 'Drop video here or click to browse'}
              </div>
              <div style={{ fontSize: 13, color: 'var(--text-secondary)' }}>
                Supports MP4, AVI, MOV, MKV
              </div>
            </motion.div>
          </div>
          )
        ) : (
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 16 }}>
              <span className="badge badge-green">Uploaded</span>
              <span style={{ fontSize: 14, fontWeight: 500 }}>{videoFile.name}</span>
            </div>

            {videoMetadata && (
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 12, marginBottom: 20 }}>
                <MetricCard label="Duration" value={`${videoMetadata.duration_seconds.toFixed(1)}s`} icon={<Clock size={20} />} color="var(--accent-blue)" />
                <MetricCard label="Resolution" value={videoMetadata.resolution} icon={<Monitor size={20} />} color="var(--accent-purple)" />
                <MetricCard label="FPS" value={videoMetadata.fps.toFixed(1)} icon={<Zap size={20} />} color="var(--accent-green)" />
                <MetricCard label="Frames" value={videoMetadata.frame_count} icon={<Layers size={20} />} color="var(--accent-orange)" />
              </div>
            )}

            <video controls src={URL.createObjectURL(videoFile)} style={{ width: '100%', borderRadius: 12 }} />

            <button
              className="btn-secondary"
              style={{ marginTop: 16 }}
              onClick={() => {
                setVideoFile(null as unknown as File)
                setVideoMetadata(null)
              }}
            >
              Upload Different Video
            </button>
          </div>
        )}

        {error && (
          <div style={{ marginTop: 16, padding: 12, background: 'rgba(239,68,68,0.1)', borderRadius: 10, color: 'var(--accent-red)', fontSize: 13 }}>
            {error}
          </div>
        )}
      </GlassCard>
    </div>
  )
}
