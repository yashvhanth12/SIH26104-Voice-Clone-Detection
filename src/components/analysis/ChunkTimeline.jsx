import React from 'react'
import { ClockIcon, ActivityIcon, InfoIcon } from '../common/Icons'

export default function ChunkTimeline({ chunks = [] }) {
  return (
    <div className="rounded-xl border border-slate-800/90 bg-slate-950/70 p-4 backdrop-blur-md space-y-3">
      <div className="flex items-center justify-between border-b border-slate-800/60 pb-3">
        <div className="flex items-center gap-2">
          <ClockIcon className="h-4 w-4 text-cyan-400" />
          <span className="text-xs font-semibold uppercase tracking-wider text-slate-200">
            Temporal Chunk Ingestion & Verdict Timeline
          </span>
        </div>
        <span className="text-[10px] font-mono text-slate-400">
          CHUNK WINDOW: 200ms // 50% HOP
        </span>
      </div>

      {chunks.length === 0 ? (
        <div className="rounded-lg bg-slate-900/40 border border-slate-800/70 p-6 text-center space-y-2">
          <div className="flex justify-center text-slate-500">
            <ActivityIcon className="h-6 w-6 animate-pulse" />
          </div>
          <div className="text-xs font-mono font-medium text-slate-300">
            Awaiting Audio Stream Segmentation
          </div>
          <p className="text-[11px] text-slate-400 max-w-md mx-auto">
            Once audio ingestion begins and stream segments are dispatched to backend inference, individual 200ms chunk classifications, spectral anomalies, and rolling confidence timestamps will populate here.
          </p>
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left font-mono text-xs">
            <thead>
              <tr className="border-b border-slate-800 text-[10px] text-slate-400 uppercase">
                <th className="py-2 px-3">Audio Chunk</th>
                <th className="py-2 px-3">Timestamp</th>
                <th className="py-2 px-3">Verdict</th>
                <th className="py-2 px-3">Confidence</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {chunks.map((chunk, index) => (
                <tr key={index} className="hover:bg-slate-900/40 transition-colors">
                  <td className="py-2 px-3 text-cyan-300">#{chunk.id || index + 1}</td>
                  <td className="py-2 px-3 text-slate-400">{chunk.timestamp}</td>
                  <td className="py-2 px-3">
                    <span
                      className={`px-2 py-0.5 rounded text-[10px] font-semibold ${
                        chunk.verdict === 'synthetic'
                          ? 'bg-rose-950/60 text-rose-300 border border-rose-500/40'
                          : chunk.verdict === 'human'
                          ? 'bg-emerald-950/60 text-emerald-300 border border-emerald-500/40'
                          : 'bg-slate-800 text-slate-400'
                      }`}
                    >
                      {chunk.verdict?.toUpperCase() || 'UNVERIFIED'}
                    </span>
                  </td>
                  <td className="py-2 px-3 text-slate-300">{chunk.confidence || '--'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Timeline Footnote */}
      <div className="flex items-center gap-1.5 text-[10px] font-mono text-slate-400 pt-1">
        <InfoIcon className="h-3 w-3 shrink-0 text-slate-400" />
        <span>Granular chunk timeline prevents false positives caused by brief background bursts.</span>
      </div>
    </div>
  )
}
