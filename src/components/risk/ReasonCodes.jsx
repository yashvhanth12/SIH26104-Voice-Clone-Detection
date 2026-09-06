import React from 'react'
import { FingerprintIcon } from '../common/Icons'

export default function ReasonCodes({ evidence = null }) {
  const hasEvidence = evidence !== null && typeof evidence === 'object'

  const spectralScore = hasEvidence && evidence.spectral !== undefined ? Math.round(evidence.spectral * 100) : null
  const temporalScore = hasEvidence && evidence.temporal !== undefined ? Math.round(evidence.temporal * 100) : null
  const embeddingScore = hasEvidence && evidence.embedding !== undefined ? Math.round(evidence.embedding * 100) : null

  return (
    <div className="rounded-xl border border-slate-800/90 bg-slate-950/70 p-4 backdrop-blur-md space-y-3 font-mono text-xs">
      <div className="flex items-center justify-between border-b border-slate-800/60 pb-3">
        <div className="flex items-center gap-2">
          <FingerprintIcon className="h-4 w-4 text-cyan-400" />
          <span className="font-semibold uppercase tracking-wider text-slate-200">
            Forensic Acoustic Evidence
          </span>
        </div>
        <span className="text-[10px] text-slate-400">
          {hasEvidence ? 'EVIDENCE EXTRACTED' : 'AWAITING TELEMETRY'}
        </span>
      </div>

      <div className="space-y-2.5">
        {/* Spectral Evidence */}
        <div className="rounded-lg bg-slate-900/50 border border-slate-800/70 p-3 space-y-1.5">
          <div className="flex items-center justify-between">
            <span className="text-slate-300 font-medium">Spectral Phase Coherence</span>
            <span className={spectralScore !== null ? (spectralScore > 75 ? 'text-rose-400 font-bold' : 'text-emerald-400 font-bold') : 'text-slate-400'}>
              {spectralScore !== null ? `${spectralScore}% Anomaly` : 'STANDBY'}
            </span>
          </div>
          <div className="h-1.5 w-full rounded-full bg-slate-800 overflow-hidden">
            <div
              style={{ width: spectralScore !== null ? `${spectralScore}%` : '0%' }}
              className={`h-full rounded-full ${spectralScore !== null && spectralScore > 75 ? 'bg-rose-500' : 'bg-cyan-500'}`}
            />
          </div>
          <p className="text-[10px] text-slate-400 font-sans leading-relaxed">
            Evaluates vocoder synthesis phase discontinuities across high frequencies (&gt; 8 kHz).
          </p>
        </div>

        {/* Temporal Evidence */}
        <div className="rounded-lg bg-slate-900/50 border border-slate-800/70 p-3 space-y-1.5">
          <div className="flex items-center justify-between">
            <span className="text-slate-300 font-medium">Temporal Dynamics & Jitter</span>
            <span className={temporalScore !== null ? (temporalScore > 75 ? 'text-rose-400 font-bold' : 'text-emerald-400 font-bold') : 'text-slate-400'}>
              {temporalScore !== null ? `${temporalScore}% Anomaly` : 'STANDBY'}
            </span>
          </div>
          <div className="h-1.5 w-full rounded-full bg-slate-800 overflow-hidden">
            <div
              style={{ width: temporalScore !== null ? `${temporalScore}%` : '0%' }}
              className={`h-full rounded-full ${temporalScore !== null && temporalScore > 75 ? 'bg-rose-500' : 'bg-cyan-500'}`}
            />
          </div>
          <p className="text-[10px] text-slate-400 font-sans leading-relaxed">
            Measures natural glottal pulse variations, micro-tremors, and organic breathing intervals.
          </p>
        </div>

        {/* Embedding Evidence */}
        <div className="rounded-lg bg-slate-900/50 border border-slate-800/70 p-3 space-y-1.5">
          <div className="flex items-center justify-between">
            <span className="text-slate-300 font-medium">Latent Embedding Distance</span>
            <span className={embeddingScore !== null ? (embeddingScore > 75 ? 'text-rose-400 font-bold' : 'text-emerald-400 font-bold') : 'text-slate-400'}>
              {embeddingScore !== null ? `${embeddingScore}% Cosine Match` : 'STANDBY'}
            </span>
          </div>
          <div className="h-1.5 w-full rounded-full bg-slate-800 overflow-hidden">
            <div
              style={{ width: embeddingScore !== null ? `${embeddingScore}%` : '0%' }}
              className={`h-full rounded-full ${embeddingScore !== null && embeddingScore > 75 ? 'bg-rose-500' : 'bg-cyan-500'}`}
            />
          </div>
          <p className="text-[10px] text-slate-400 font-sans leading-relaxed">
            Calculates cosine proximity against known diffusion / GAN voice cloning latent manifolds.
          </p>
        </div>
      </div>
    </div>
  )
}
