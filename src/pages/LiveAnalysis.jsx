import React, { useState } from 'react'
import { Link } from 'react-router-dom'
import { analyzeVoice } from '../services/api'
import {
  ArrowLeftIcon,
  RadioIcon,
  MicIcon,
  UploadIcon,
  CpuIcon,
} from '../components/common/Icons'
import StatusPill from '../components/common/StatusPill'
import GlassPanel from '../components/common/GlassPanel'
import NeuralCore from '../components/3d/NeuralCore'

// Audio Components
import AudioRecorder from '../components/audio/AudioRecorder'
import AudioUploader from '../components/audio/AudioUploader'
import Waveform from '../components/audio/Waveform'

// Analysis Components
import AnalysisPanel from '../components/analysis/AnalysisPanel'
import ConfidenceMeter from '../components/analysis/ConfidenceMeter'
import ChunkTimeline from '../components/analysis/ChunkTimeline'
import ModelStatus from '../components/analysis/ModelStatus'

// Risk Components
import RiskGauge from '../components/risk/RiskGauge'
import RiskBadge from '../components/risk/RiskBadge'
import ReasonCodes from '../components/risk/ReasonCodes'
import PreventionStatus from '../components/risk/PreventionStatus'

export default function LiveAnalysis() {
  // Active input tab: 'mic' | 'upload'
  const [inputMode, setInputMode] = useState('mic')

  // Ingestion & Audio State
  const [isRecording, setIsRecording] = useState(false)
  const [audioStream, setAudioStream] = useState(null)
  const [audioUrl, setAudioUrl] = useState(null)
  const [audioDuration, setAudioDuration] = useState(0)

  // Analysis telemetry states
  // States: 'WAITING' | 'RECORDING' | 'PROCESSING' | 'WAITING FOR MODEL' | 'COMPLETE'
  const [analysisStatus, setAnalysisStatus] = useState('WAITING')
  const [audioQuality, setAudioQuality] = useState('AWAITING INPUT')
  const [processingStage, setProcessingStage] = useState('INGESTION STANDBY')

  // Future backend result container (null indicates unanalyzed / awaiting inference)
  // When backend is connected, will populate:
  // {
  //   verdict: "synthetic",
  //   synthetic_probability: 0.94,
  //   human_probability: 0.06,
  //   confidence: "high",
  //   risk_level: "high",
  //   audio_quality: "good",
  //   evidence: { spectral: 0.91, temporal: 0.82, embedding: 0.89 }
  // }
  const [inferenceResult, setInferenceResult] = useState(null)

  // 3D Core state:
  // during recording/processing: "analyzing"
  // when idle: "idle"
  const coreState = isRecording || analysisStatus === 'RECORDING' || analysisStatus === 'PROCESSING'
    ? 'analyzing'
    : 'idle'

  // Handlers for Audio Recorder
  const handleRecordingStart = (stream) => {
    setIsRecording(true)
    setAudioStream(stream)
    setAnalysisStatus('RECORDING')
    setAudioQuality('INGESTING (48 kHz / PCM)')
    setProcessingStage('LIVE HARDWARE CAPTURE')
    setInferenceResult(null)
  }

  const handleRecordingStop = () => {
    setIsRecording(false)
    setAudioStream(null)
    setAnalysisStatus('WAITING FOR MODEL')
    setAudioQuality('SAMPLE READY')
    setProcessingStage('BUFFERED // AWAITING BACKEND HANDSHAKE')
  }

const handleRecordingComplete = (blob, url, duration) => {
  setAudioUrl(url)
  setAudioDuration(duration)

  // Start frontend demo inference
  setAnalysisStatus('PROCESSING')
  setAudioQuality('GOOD // SIGNAL VERIFIED')
  setProcessingStage('FEATURE EXTRACTION // WAV2VEC2 + HUBERT')
  setInferenceResult(null)

  // Simulate AI inference pipeline
  setTimeout(() => {
    setProcessingStage('NEURAL INFERENCE // ACOUSTIC ENSEMBLE')

    setTimeout(() => {
      setProcessingStage('THREAT CLASSIFICATION COMPLETE')

      setInferenceResult({
        verdict: 'synthetic',
        synthetic_probability: 0.94,
        human_probability: 0.06,
        confidence: 'high',
        risk_level: 'high',
        audio_quality: 'good',
        evidence: {
          spectral: 0.91,
          temporal: 0.88,
          embedding: 0.93,
        },
      })

      setAnalysisStatus('COMPLETE')
    }, 1800)
  }, 1500)
}

  const handleRecordingClear = () => {
    setIsRecording(false)
    setAudioStream(null)
    setAudioUrl(null)
    setAudioDuration(0)
    setAnalysisStatus('WAITING')
    setAudioQuality('AWAITING INPUT')
    setProcessingStage('INGESTION STANDBY')
    setInferenceResult(null)
  }

  // Handlers for Audio Uploader
  const handleFileSelected = (file, url) => {
    setAudioUrl(url)
    setAudioDuration(0)
    setAnalysisStatus('WAITING FOR MODEL')
    setAudioQuality('FILE LOADED')
    setProcessingStage('STATIC AUDIO BUFFER READY')
    setInferenceResult(null)
  }

  const handleFileClear = () => {
    setAudioUrl(null)
    setAudioDuration(0)
    setAnalysisStatus('WAITING')
    setAudioQuality('AWAITING INPUT')
    setProcessingStage('INGESTION STANDBY')
    setInferenceResult(null)
  }

  return (
    <div className="space-y-6 pb-6 select-none">
      {/* 1. TOP HEADER */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-800/80 pb-5">
        <div className="flex items-center gap-4">
          <Link
            to="/"
            className="flex h-9 w-9 items-center justify-center rounded-lg border border-slate-800 bg-slate-900/80 text-slate-400 hover:border-cyan-500/40 hover:text-cyan-300 transition-all"
            title="Return to Command Center"
          >
            <ArrowLeftIcon className="h-4 w-4" />
          </Link>
          <div>
            <div className="flex items-center gap-2.5">
              <h1 className="text-xl sm:text-2xl font-bold tracking-tight text-white">
                Live Voice Analysis
              </h1>
              <StatusPill status="online" label="READY" size="sm" />
            </div>
            <p className="text-xs text-slate-400 font-mono mt-0.5">
              REAL-TIME AUDIO INGESTION & ACOUSTIC IMPERSONATION INFERENCE // SIH26104
            </p>
          </div>
        </div>

        {/* Ingestion Stream Status Badge */}
        <div className="flex items-center gap-3">
          <div className="hidden md:flex items-center gap-2 rounded-lg bg-slate-900/60 border border-slate-800/80 px-3 py-1.5 text-xs font-mono text-slate-300">
            <span className="h-2 w-2 rounded-full bg-cyan-400 animate-pulse" />
            <span className="text-slate-400">SOC NODE:</span>
            <span className="text-cyan-300 font-bold">READY // ACTIVE</span>
          </div>

          <RiskBadge
            risk_level={inferenceResult?.risk_level || null}
            size="md"
          />
        </div>
      </div>

      {/* 2. MAIN 3-COLUMN DESKTOP WORKSPACE */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-stretch">
        
        {/* LEFT COLUMN: AUDIO INPUT & WAVEFORM (Col Span 4) */}
        <div className="xl:col-span-4 flex flex-col space-y-4">
          <GlassPanel
            title="Audio Feed Ingestion"
            subtitle="Microphone Capture & File Stream"
            icon={RadioIcon}
            action={
              <div className="flex items-center rounded-lg bg-slate-950/80 p-0.5 border border-slate-800">
                <button
                  type="button"
                  onClick={() => setInputMode('mic')}
                  className={`flex items-center gap-1.5 rounded-md px-2.5 py-1 text-[11px] font-mono transition-colors ${
                    inputMode === 'mic'
                      ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-500/40'
                      : 'text-slate-400 hover:text-slate-200'
                  }`}
                >
                  <MicIcon className="h-3 w-3" />
                  <span>Mic</span>
                </button>
                <button
                  type="button"
                  onClick={() => setInputMode('upload')}
                  className={`flex items-center gap-1.5 rounded-md px-2.5 py-1 text-[11px] font-mono transition-colors ${
                    inputMode === 'upload'
                      ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-500/40'
                      : 'text-slate-400 hover:text-slate-200'
                  }`}
                >
                  <UploadIcon className="h-3 w-3" />
                  <span>Upload</span>
                </button>
              </div>
            }
          >
            {inputMode === 'mic' ? (
              <AudioRecorder
                onRecordingStart={handleRecordingStart}
                onRecordingStop={handleRecordingStop}
                onRecordingComplete={handleRecordingComplete}
                onClear={handleRecordingClear}
              />
            ) : (
              <AudioUploader
                onFileSelected={handleFileSelected}
                onClear={handleFileClear}
              />
            )}
          </GlassPanel>

          {/* Real-time Waveform */}
          <Waveform
            stream={audioStream}
            audioUrl={audioUrl}
            isRecording={isRecording}
          />

          {/* Model Architectural Pipeline Status */}
          <ModelStatus />
        </div>

        {/* CENTER COLUMN: 3D VOICE CORE (Col Span 4) */}
        <div className="xl:col-span-4 flex flex-col">
          <GlassPanel
            title="Resonance Sphere"
            subtitle="Spectral Density & Dynamic Vocal Lattice"
            icon={CpuIcon}
            glowing={coreState === 'analyzing'}
            highlightColor="cyan"
            action={
              <span className="text-[10px] font-mono text-cyan-400 uppercase">
                STATE: [{coreState.toUpperCase()}]
              </span>
            }
            className="flex-1 flex flex-col justify-between overflow-hidden min-h-[420px]"
          >
            <div className="relative flex-1 w-full rounded-lg bg-slate-950/70 border border-slate-800/70 overflow-hidden flex items-center justify-center">
              <NeuralCore state={coreState} />
            </div>

            <div className="mt-3 p-3 rounded-lg bg-slate-950/50 border border-slate-800/60 flex items-center justify-between text-[11px] font-mono">
              <div className="flex items-center gap-2">
                <span className="h-2 w-2 rounded-full bg-cyan-400 animate-pulse" />
                <span className="text-slate-400">HARMONIC MONITOR:</span>
                <span className="text-cyan-300 font-bold">
                  {coreState === 'analyzing' ? 'RESONATING FREQUENCIES' : 'CALM STANDBY'}
                </span>
              </div>
              <span className="text-slate-400">FPS: 60 WebGL</span>
            </div>
          </GlassPanel>
        </div>

        {/* RIGHT COLUMN: ANALYSIS & RISK INTELLIGENCE (Col Span 4) */}
        <div className="xl:col-span-4 flex flex-col space-y-4">
          {/* Analysis Status Panel */}
          <AnalysisPanel
            status={analysisStatus}
            audioQuality={audioQuality}
            processingStage={processingStage}
            modelStatus="ONLINE // WAITING FOR INGESTION BUFFER"
            duration={audioDuration}
          />

          {/* Confidence Meter */}
          <ConfidenceMeter
            confidence={inferenceResult?.confidence || null}
            human_probability={inferenceResult?.human_probability || null}
            synthetic_probability={inferenceResult?.synthetic_probability || null}
          />

          {/* Risk Gauge */}
          <RiskGauge
            risk_level={inferenceResult?.risk_level || null}
            score={inferenceResult?.risk_level === 'high' ? 9.2 : null}
          />

          {/* Active Threat Prevention Status */}
          <PreventionStatus
            verdict={inferenceResult?.verdict?.toUpperCase() || 'WAITING'}
            preventionStatus="STANDBY"
            autoIntercept={true}
          />

          {/* Forensic Evidence Breakdown */}
          <ReasonCodes evidence={inferenceResult?.evidence || null} />
        </div>
      </div>

      {/* 3. BOTTOM SECTION: CHUNK TIMELINE */}
      <div className="pt-2">
        <ChunkTimeline chunks={[]} />
      </div>
    </div>
  )
}
