import React from 'react'
import { scoreBand, type ScoreBand } from '../lib/format'

interface ScoreRingProps {
  score: number | null | undefined
  size?: number
  strokeWidth?: number
  label?: string
  grade?: string
}

const RING_TONES: Record<ScoreBand, { stroke: string; glow: string; text: string }> = {
  none: { stroke: '#71717a', glow: 'rgba(113,113,122,0.16)', text: 'text-[var(--ink-3)]' },
  good: { stroke: '#10b981', glow: 'rgba(16,185,129,0.20)', text: 'text-emerald-500 dark:text-emerald-400' },
  warn: { stroke: '#f59e0b', glow: 'rgba(245,158,11,0.20)', text: 'text-amber-600 dark:text-amber-400' },
  bad: { stroke: '#f43f5e', glow: 'rgba(244,63,94,0.22)', text: 'text-rose-600 dark:text-rose-400' },
}

export const ScoreRing: React.FC<ScoreRingProps> = ({ score, size = 92, strokeWidth = 7, label, grade }) => {
  const r = (size - strokeWidth) / 2
  const c = 2 * Math.PI * r
  const safe = typeof score === 'number' && !Number.isNaN(score) ? Math.max(0, Math.min(100, score)) : 0
  const tone = RING_TONES[scoreBand(score != null ? safe : null)]

  return (
    <div className="relative inline-flex flex-col items-center justify-center shrink-0">
      <svg
        width={size}
        height={size}
        viewBox={`0 0 ${size} ${size}`}
        className="-rotate-90"
        style={{ filter: `drop-shadow(0 0 10px ${tone.glow})` }}
        role="img"
        aria-label={`${label || 'Score'}: ${score != null ? Math.round(safe) : 'N/A'} out of 100`}
      >
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="var(--hairline-strong)" strokeWidth={strokeWidth} />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke={tone.stroke}
          strokeWidth={strokeWidth}
          strokeLinecap="round"
          strokeDasharray={c}
          strokeDashoffset={c * (1 - safe / 100)}
          style={{ transition: 'stroke-dashoffset 520ms cubic-bezier(0.16, 1, 0.3, 1)' }}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="text-[22px] font-bold tracking-tight tnum leading-none text-[var(--ink-1)]">
          {score != null ? Math.round(safe) : '—'}
        </span>
        {grade && <span className={`mt-0.5 text-[11px] font-semibold tracking-wide ${tone.text}`}>{grade}</span>}
      </div>
    </div>
  )
}
