import { useEffect, useRef } from 'react'
import { useAnalysisStore } from '../stores/analysisStore'
import type { ProgressMessage } from '../api/types'
import { getMovements } from '../api/client'

export function useAnalysisWebSocket() {
  const sessionId = useAnalysisStore((s) => s.sessionId)
  const setAnalysisProgress = useAnalysisStore((s) => s.setAnalysisProgress)
  const setMovements = useAnalysisStore((s) => s.setMovements)
  const setAnalysisComplete = useAnalysisStore((s) => s.setAnalysisComplete)
  const setIsAnalyzing = useAnalysisStore((s) => s.setIsAnalyzing)
  const wsRef = useRef<WebSocket | null>(null)

  useEffect(() => {
    if (!sessionId) return

    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const token = localStorage.getItem('access_token') ?? ''
    const ws = new WebSocket(`${protocol}//${window.location.host}/api/ws/${sessionId}?token=${encodeURIComponent(token)}`)
    wsRef.current = ws

    ws.onopen = () => {
      // Send periodic pings to keep alive
      const pingInterval = setInterval(() => {
        if (ws.readyState === WebSocket.OPEN) {
          ws.send('ping')
        }
      }, 30000)
      ws.addEventListener('close', () => clearInterval(pingInterval))
    }

    ws.onmessage = (event) => {
      try {
        const data: ProgressMessage = JSON.parse(event.data)

        if (data.type === 'progress') {
          setAnalysisProgress({
            current: data.current || 0,
            total: data.total || 0,
            message: data.message || '',
          })
        } else if (data.type === 'complete') {
          setAnalysisProgress(null)
          setIsAnalyzing(false)
          setAnalysisComplete(true)
          // Fetch updated movements
          if (sessionId) {
            getMovements(sessionId).then(setMovements).catch(console.error)
          }
        } else if (data.type === 'error') {
          setAnalysisProgress(null)
          setIsAnalyzing(false)
          console.error('Analysis error:', data.message)
        }
      } catch {
        // Ignore parse errors
      }
    }

    ws.onerror = () => {
      console.warn('WebSocket error, falling back to polling')
    }

    return () => {
      ws.close()
      wsRef.current = null
    }
  }, [sessionId, setAnalysisProgress, setMovements, setAnalysisComplete, setIsAnalyzing])
}
