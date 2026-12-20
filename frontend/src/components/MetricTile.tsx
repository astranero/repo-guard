import React from 'react'

export interface MetricTileProps {
  label: string
  value: string | number
  sub: string
  tone: string
  icon: React.ReactNode
  variant?: 'card' | 'surface'
}

const TILE_VARIANT = {
  card: {
    container: 'rg-card rounded-2xl p-4',
    header: 'flex items-center justify-between',
    value: 'mt-1.5 text-xl font-bold tnum',
    sub: 'mt-0.5 text-[11px] text-[var(--ink-3)]',
  },
  surface: {
    container: 'rg-surface-alt rounded-xl border rg-divider p-3.5',
    header: 'flex items-center justify-between text-xs text-[var(--ink-3)]',
    value: 'mt-1 text-base font-bold tnum',
    sub: 'mt-0.5 text-[11px] text-[var(--ink-3)] tnum',
  },
} as const

export const MetricTile: React.FC<MetricTileProps> = ({
  label,
  value,
  sub,
  tone,
  icon,
  variant = 'card',
}) => {
  const styles = TILE_VARIANT[variant]
  return (
    <div className={styles.container}>
      <div className={styles.header}>
        <span className="text-xs text-[var(--ink-3)]">{label}</span>
        {icon}
      </div>
      <div className={`${styles.value} ${tone}`}>{value}</div>
      <div className={styles.sub}>{sub}</div>
    </div>
  )
}
