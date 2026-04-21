import { create } from 'zustand'
import type { VideoMetadata, MotionSegment, Movement, AnalysisSettings, EfficiencySummary } from '../api/types'

interface AnalysisState {
  // Session
  sessionId: string | null

  // Workflow
  currentStep: number

  // Video
  videoFile: File | null
  videoMetadata: VideoMetadata | null
  videoUrl: string | null

  // Segments
  segments: MotionSegment[]

  // Analysis
  movements: Movement[]
  analysisComplete: boolean
  analysisProgress: { current: number; total: number; message: string } | null
  isAnalyzing: boolean

  // Annotated video
  annotatedVideoReady: boolean
  efficiencySummary: EfficiencySummary | null

  // Settings
  settings: AnalysisSettings

  // Loading states
  isDetecting: boolean
  isGeneratingVideo: boolean
  isGeneratingPdf: boolean

  // Actions
  setSessionId: (id: string) => void
  setVideoFile: (file: File) => void
  setVideoMetadata: (meta: VideoMetadata | null) => void
  setVideoUrl: (url: string) => void
  setSegments: (segments: MotionSegment[]) => void
  setMovements: (movements: Movement[]) => void
  updateMovement: (segmentId: number, updated: Movement) => void
  setAnalysisComplete: (complete: boolean) => void
  setAnalysisProgress: (progress: { current: number; total: number; message: string } | null) => void
  setIsAnalyzing: (v: boolean) => void
  setIsDetecting: (v: boolean) => void
  setAnnotatedVideoReady: (v: boolean) => void
  setEfficiencySummary: (s: EfficiencySummary | null) => void
  setIsGeneratingVideo: (v: boolean) => void
  setIsGeneratingPdf: (v: boolean) => void
  setSettings: (settings: Partial<AnalysisSettings>) => void
  advanceStep: () => void
  goToStep: (step: number) => void
  reset: () => void
}

const defaultSettings: AnalysisSettings = {
  confidence_threshold: 1.01,
  frame_sample_rate: 1,
  use_hand_tracking: true,
  detect_multi_movements: true,
  use_learning: true,
  analysis_mode: 'video_clips',
}

export const useAnalysisStore = create<AnalysisState>((set) => ({
  sessionId: null,
  currentStep: 0,
  videoFile: null,
  videoMetadata: null,
  videoUrl: null,
  segments: [],
  movements: [],
  analysisComplete: false,
  analysisProgress: null,
  isAnalyzing: false,
  annotatedVideoReady: false,
  efficiencySummary: null,
  settings: { ...defaultSettings },
  isDetecting: false,
  isGeneratingVideo: false,
  isGeneratingPdf: false,

  setSessionId: (id) => set({ sessionId: id }),
  setVideoFile: (file) => set({ videoFile: file }),
  setVideoMetadata: (meta) => set({ videoMetadata: meta }),
  setVideoUrl: (url) => set({ videoUrl: url }),
  setSegments: (segments) => set({ segments }),
  setMovements: (movements) => set({ movements }),
  updateMovement: (segmentId, updated) =>
    set((state) => ({
      movements: state.movements.map((m) =>
        m.segment_id === segmentId ? updated : m
      ),
    })),
  setAnalysisComplete: (complete) => set({ analysisComplete: complete }),
  setAnalysisProgress: (progress) => set({ analysisProgress: progress }),
  setIsAnalyzing: (v) => set({ isAnalyzing: v }),
  setIsDetecting: (v) => set({ isDetecting: v }),
  setAnnotatedVideoReady: (v) => set({ annotatedVideoReady: v }),
  setEfficiencySummary: (s) => set({ efficiencySummary: s }),
  setIsGeneratingVideo: (v) => set({ isGeneratingVideo: v }),
  setIsGeneratingPdf: (v) => set({ isGeneratingPdf: v }),
  setSettings: (newSettings) =>
    set((state) => ({ settings: { ...state.settings, ...newSettings } })),
  advanceStep: () => set((state) => ({ currentStep: Math.min(state.currentStep + 1, 4) })),
  goToStep: (step) => set({ currentStep: step }),
  reset: () =>
    set({
      sessionId: null,
      currentStep: 0,
      videoFile: null,
      videoMetadata: null,
      videoUrl: null,
      segments: [],
      movements: [],
      analysisComplete: false,
      analysisProgress: null,
      isAnalyzing: false,
      annotatedVideoReady: false,
      efficiencySummary: null,
      settings: { ...defaultSettings },
      isDetecting: false,
      isGeneratingVideo: false,
      isGeneratingPdf: false,
    }),
}))
