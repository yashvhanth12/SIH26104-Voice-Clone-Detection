import React from 'react'
import { ShieldAlertIcon } from '../common/Icons'

export default function PreventionStatus({
  verdict = 'WAITING',
  preventionStatus = 'STANDBY',
  autoIntercept = true,
}) {
  const isTriggered = verdict?.toLowerCase() === 'synthetic'

  return (
    <div className="rounded-xl border border-slate-800/90 bg-slate-950/70 p-4 backdrop-blur-md space-y-3 font-mono text-xs">
      <div className="flex items-center justify-between border-b border-slate-800/60 pb-3">
        <div className="flex items-center gap-2">
          <ShieldAlertIcon className={`h-4 w-4 ${isTriggered ? 'text-rose-400' : 'text-cyan-400'}`} />
          <span className="font-semibold uppercase tracking-wider text-slate-200">
            Active Threat Interceptor
          </span>
        </div>
        <span
          className={`text-[10px] px-2 py-0.5 rounded border ${
            isTriggered
              ? 'bg-rose-950/60 border-rose-500/50 text-rose-300'
              : 'bg-slate-900 border-slate-800 text-slate-400'
          }`}
        >
          {preventionStatus}
        </span>
      </div>

      <div className="grid grid-cols-2 gap-2 text-[11px]">
        <div className="p-2.5 rounded bg-slate-900/60 border border-slate-800/70">
          <span className="text-[10px] text-slate-400 block">CURRENT VERDICT</span>
          <span
            className={`font-bold ${
              verdict === 'SYNTHETIC'
                ? 'text-rose-400'
                : verdict === 'HUMAN'
                ? 'text-emerald-400'
                : 'text-slate-300'
            }`}
          >
            {verdict}
          </span>
        </div>

        <div className="p-2.5 rounded bg-slate-900/60 border border-slate-800/70">
          <span className="text-[10px] text-slate-400 block">PREVENTION POLICY</span>
          <span className="text-cyan-400 font-bold">
            {autoIntercept ? 'AUTO-DROP STREAM' : 'ALERT ONLY'}
          </span>
        </div>
      </div>

      <div className="space-y-1.5 pt-1">
        <span className="text-[10px] text-slate-400 block uppercase">
          Automated Response Protocols:
        </span>
        <div className="space-y-1 text-[11px] text-slate-400">
          <div className="flex items-center justify-between p-2 rounded bg-slate-900/40 border border-slate-800/50">
            <span>SIP / WebRTC Call Termination</span>
            <span className="text-cyan-400 text-[10px]">ARMED</span>
          </div>
          <div className="flex items-center justify-between p-2 rounded bg-slate-900/40 border border-slate-800/50">
            <span>Voice Biometric Lockout</span>
            <span className="text-cyan-400 text-[10px]">ARMED</span>
          </div>
        </div>
      </div>
    </div>
  )
}
