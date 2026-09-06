import React, { useState, useEffect } from 'react'
import { BellIcon, ShieldCheckIcon } from '../common/Icons'
import StatusPill from '../common/StatusPill'

export default function Navbar() {
  const [timeString, setTimeString] = useState('')

  useEffect(() => {
    const updateTime = () => {
      const now = new Date()
      setTimeString(now.toTimeString().split(' ')[0] + ' UTC')
    }
    updateTime()
    const timer = setInterval(updateTime, 1000)
    return () => clearInterval(timer)
  }, [])

  return (
    <header className="sticky top-0 z-20 flex h-16 w-full items-center justify-between border-b border-slate-800/80 bg-slate-950/70 px-6 backdrop-blur-xl select-none">
      {/* Left: Operational Context & Status */}
      <div className="flex items-center gap-4">
        <div className="flex items-center gap-2">
          <StatusPill status="online" size="sm" />
          <span className="hidden sm:inline-block text-[11px] font-mono text-slate-400">
            • LATENCY: <span className="text-cyan-400">14ms</span>
          </span>
        </div>

        <div className="hidden md:flex items-center gap-2 rounded-md bg-slate-900/60 px-2.5 py-1 text-[11px] font-mono text-slate-300 border border-slate-800/80">
          <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse"></span>
          <span>INGESTION:</span>
          <span className="text-cyan-400 font-semibold">DUAL-BAND REALTIME</span>
        </div>
      </div>

      {/* Right: SOC Clock, Notifications, User/Operator */}
      <div className="flex items-center gap-4">
        {/* Real-time Clock */}
        <div className="hidden lg:flex flex-col items-end">
          <div className="flex items-center gap-1.5 text-xs font-mono text-cyan-400">
            <span className="text-[10px] text-slate-400">SYS TIME:</span>
            <span>{timeString || '12:00:00 UTC'}</span>
          </div>
          <span className="text-[10px] font-mono text-slate-400">PROTOCOL: AES-256 GCM</span>
        </div>

        <div className="h-6 w-px bg-slate-800 hidden sm:block" />

        {/* Notifications */}
        <button
          type="button"
          aria-label="System Notifications"
          className="relative flex h-9 w-9 items-center justify-center rounded-lg border border-slate-800 bg-slate-900/60 text-slate-300 transition-colors hover:border-cyan-500/40 hover:text-cyan-300"
        >
          <BellIcon className="h-4 w-4" />
          <span className="absolute -top-1 -right-1 flex h-2.5 w-2.5">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-cyan-400 opacity-75"></span>
            <span className="relative inline-flex rounded-full h-2.5 w-2.5 bg-cyan-500"></span>
          </span>
        </button>

        {/* SOC Operator Area */}
        <div className="flex items-center gap-3 pl-1">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-cyan-500/30 bg-gradient-to-tr from-cyan-950 to-blue-900/60 text-cyan-400 font-mono text-xs font-bold shadow-[0_0_10px_rgba(6,182,212,0.15)]">
            OP
          </div>
          <div className="hidden xl:flex flex-col text-left">
            <div className="flex items-center gap-1 text-xs font-semibold text-slate-200">
              <span>SEC-OP: 0492</span>
              <ShieldCheckIcon className="h-3 w-3 text-cyan-400" />
            </div>
            <span className="text-[10px] font-mono text-slate-400">SOC Level 3 Analyst</span>
          </div>
        </div>
      </div>
    </header>
  )
}
