import React, { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { Check, ChevronDown, Search } from 'lucide-react'

export interface SelectOption {
  value: string
  label: string
  count?: number
  dotClass?: string
}

interface SelectMenuProps {
  value: string
  options: SelectOption[]
  onChange: (value: string) => void
  ariaLabel: string
  prefix?: string
  searchableThreshold?: number
  align?: 'left' | 'right'
  minMenuWidth?: number
  className?: string
}

interface PopoverPos {
  left: number
  top?: number
  bottom?: number
  minWidth: number
}

interface SelectKeyOpts {
  open: boolean
  filtered: SelectOption[]
  highlight: number
  onClose: () => void
  onMove: (delta: number) => void
  onChoose: (v: string) => void
}

function getNextHighlight(cur: number, delta: number, total: number): number {
  if (total <= 0) return 0
  return (cur + delta + total) % total
}

function computePopoverPos(
  rect: DOMRect,
  align: 'left' | 'right',
  minMenuWidth: number,
  showSearch: boolean,
  optionCount: number
): PopoverPos {
  const vw = window.innerWidth
  const vh = window.innerHeight
  const width = Math.min(Math.max(minMenuWidth, rect.width), Math.max(120, vw - 16))
  const rawLeft = align === 'right' ? rect.right - width : rect.left
  const left = Math.max(8, Math.min(vw - width - 8, rawLeft))
  const estHeight = Math.min(264, Math.max(1, optionCount) * 30 + 16) + (showSearch ? 38 : 0)
  const spaceBelow = vh - rect.bottom - 8
  const spaceAbove = rect.top - 8
  if (spaceBelow < estHeight && spaceAbove > spaceBelow) {
    return { left, bottom: vh - rect.top + 6, minWidth: width }
  }
  return { left, top: rect.bottom + 6, minWidth: width }
}

function handleSelectKey(e: React.KeyboardEvent, opts: SelectKeyOpts): void {
  if (!opts.open) return
  e.stopPropagation()
  e.nativeEvent.stopPropagation()
  if (e.key === 'Escape') {
    e.preventDefault()
    opts.onClose()
    return
  }
  if (e.key === 'ArrowDown') {
    e.preventDefault()
    opts.onMove(1)
    return
  }
  if (e.key === 'ArrowUp') {
    e.preventDefault()
    opts.onMove(-1)
    return
  }
  if (e.key === 'Enter' && opts.filtered[opts.highlight]) {
    e.preventDefault()
    opts.onChoose(opts.filtered[opts.highlight].value)
  }
}

function usePopoverLifecycle(opts: {
  open: boolean
  rootRef: React.RefObject<HTMLDivElement | null>
  triggerRef: React.RefObject<HTMLButtonElement | null>
  popoverRef: React.RefObject<HTMLDivElement | null>
  onClose: () => void
}) {
  const { open, rootRef, triggerRef, popoverRef, onClose } = opts
  useEffect(() => {
    if (!open) return
    const onDocDown = (e: MouseEvent) => {
      const target = e.target as Node
      if (rootRef.current?.contains(target) || popoverRef.current?.contains(target)) return
      onClose()
    }
    const onResize = () => onClose()
    const onScroll = (e: Event) => {
      if (popoverRef.current?.contains(e.target as Node)) return
      onClose()
    }
    const onWinEscape = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return
      e.preventDefault()
      e.stopPropagation()
      onClose()
      triggerRef.current?.focus()
    }
    document.addEventListener('mousedown', onDocDown)
    window.addEventListener('resize', onResize)
    window.addEventListener('scroll', onScroll, true)
    window.addEventListener('keydown', onWinEscape, true)
    return () => {
      document.removeEventListener('mousedown', onDocDown)
      window.removeEventListener('resize', onResize)
      window.removeEventListener('scroll', onScroll, true)
      window.removeEventListener('keydown', onWinEscape, true)
    }
  }, [open, rootRef, triggerRef, popoverRef, onClose])
}

const OptionRow: React.FC<{
  opt: SelectOption
  active: boolean
  focused: boolean
  onHover: () => void
  onSelect: () => void
}> = ({ opt, active, focused, onHover, onSelect }) => (
  <button
    type="button"
    role="option"
    aria-selected={active}
    onMouseEnter={onHover}
    onClick={onSelect}
    className={`flex w-full items-center justify-between gap-2.5 rounded-lg px-2.5 py-1.5 text-left text-xs transition-colors cursor-pointer ${
      focused ? 'bg-[var(--l2)] text-[var(--ink-1)]' : 'text-[var(--ink-2)] hover:bg-[var(--l2)]'
    } ${active ? 'ui-strong text-[var(--ink-1)]' : 'ui-label'}`}
  >
    <span className="inline-flex items-center gap-2 min-w-0">
      <span className="inline-flex h-3.5 w-3.5 shrink-0 items-center justify-center">
        {active ? (
          <Check className="h-3.5 w-3.5 text-indigo-400" strokeWidth={2.5} />
        ) : opt.dotClass ? (
          <span className={`h-2 w-2 rounded-full ${opt.dotClass}`} />
        ) : null}
      </span>
      <span className="truncate">{opt.label}</span>
    </span>
    {opt.count !== undefined && (
      <span className="shrink-0 rounded-md bg-[var(--l0)] px-1.5 py-0.5 font-mono text-[10.5px] text-[var(--ink-3)] tnum">
        {opt.count}
      </span>
    )}
  </button>
)

const MenuPopover: React.FC<{
  popoverRef: React.RefObject<HTMLDivElement | null>
  pos: PopoverPos
  options: SelectOption[]
  value: string
  showSearch: boolean
  query: string
  highlight: number
  searchRef: React.RefObject<HTMLInputElement | null>
  onQueryChange: (q: string) => void
  onHover: (idx: number) => void
  onSelect: (val: string) => void
}> = ({ popoverRef, pos, options, value, showSearch, query, highlight, searchRef, onQueryChange, onHover, onSelect }) =>
  createPortal(
    <div
      ref={popoverRef}
      role="listbox"
      style={{ left: pos.left, top: pos.top, bottom: pos.bottom, minWidth: pos.minWidth, maxWidth: 'calc(100vw - 16px)' }}
      className="fixed z-[70] overflow-hidden rounded-xl border border-[var(--hairline-strong)] bg-[var(--l1)] shadow-2xl shadow-black/45 animate-fade-up"
    >
      {showSearch && (
        <div className="flex items-center gap-2 border-b rg-divider bg-[var(--l0)]/70 px-2.5 py-1.5">
          <Search className="h-3.5 w-3.5 shrink-0 text-[var(--ink-3)]" />
          <input
            ref={searchRef}
            type="text"
            value={query}
            onChange={(e) => onQueryChange(e.target.value)}
            placeholder="Filter options…"
            className="w-full bg-transparent text-xs text-[var(--ink-1)] placeholder:text-[var(--ink-3)] focus:outline-none"
          />
        </div>
      )}
      <div className="max-h-64 overflow-y-auto p-1">
        {options.length === 0 ? (
          <div className="px-2.5 py-3 text-center text-[11.5px] text-[var(--ink-3)]">No matching options</div>
        ) : (
          options.map((opt, idx) => (
            <OptionRow
              key={opt.value}
              opt={opt}
              active={opt.value === value}
              focused={idx === highlight}
              onHover={() => onHover(idx)}
              onSelect={() => onSelect(opt.value)}
            />
          ))
        )}
      </div>
    </div>,
    document.body
  )

const SelectTrigger: React.FC<{
  triggerRef: React.RefObject<HTMLButtonElement | null>
  open: boolean
  selected: SelectOption | undefined
  ariaLabel: string
  prefix?: string
  onToggle: () => void
}> = ({ triggerRef, open, selected, ariaLabel, prefix, onToggle }) => (
  <button
    ref={triggerRef}
    type="button"
    onClick={onToggle}
    aria-label={ariaLabel}
    aria-haspopup="listbox"
    aria-expanded={open}
    className={`inline-flex h-8 items-center justify-between gap-2 rounded-lg border px-2.5 text-xs ui-label transition-colors cursor-pointer ${
      open
        ? 'border-indigo-500/60 bg-[var(--l2)] text-[var(--ink-1)]'
        : 'rg-divider bg-[var(--l0)] text-[var(--ink-1)] hover:border-[var(--hairline-strong)] hover:bg-[var(--l2)]'
    }`}
  >
    <span className="inline-flex items-center gap-1.5 min-w-0">
      {selected?.dotClass && <span className={`h-2 w-2 shrink-0 rounded-full ${selected.dotClass}`} />}
      {prefix && <span className="text-[var(--ink-3)] font-normal">{prefix}</span>}
      <span className="truncate max-w-[140px]">{selected?.label || 'All'}</span>
      {selected?.count !== undefined && (
        <span className="rounded bg-[var(--l2)] px-1.5 py-0.2 font-mono text-[10.5px] text-[var(--ink-3)] tnum">
          {selected.count}
        </span>
      )}
    </span>
    <ChevronDown className={`h-3.5 w-3.5 shrink-0 text-[var(--ink-3)] transition-transform duration-150 ${open ? 'rotate-180 text-indigo-400' : ''}`} />
  </button>
)

function useSelectMenuState(opts: {
  value: string
  options: SelectOption[]
  onChange: (value: string) => void
  showSearch: boolean
  align: 'left' | 'right'
  minMenuWidth: number
}) {
  const { value, options, onChange, showSearch, align, minMenuWidth } = opts
  const [open, setOpen] = useState(false)
  const [query, setQuery] = useState('')
  const [highlight, setHighlight] = useState(0)
  const [pos, setPos] = useState<PopoverPos | null>(null)
  const rootRef = useRef<HTMLDivElement>(null)
  const triggerRef = useRef<HTMLButtonElement>(null)
  const popoverRef = useRef<HTMLDivElement>(null)
  const searchRef = useRef<HTMLInputElement>(null)

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase()
    return q ? options.filter((o) => o.label.toLowerCase().includes(q) || o.value.toLowerCase().includes(q)) : options
  }, [options, query])

  const closeMenu = useCallback(() => setOpen(false), [])
  usePopoverLifecycle({ open, rootRef, triggerRef, popoverRef, onClose: closeMenu })

  useLayoutEffect(() => {
    if (!open || !triggerRef.current) return
    setPos(computePopoverPos(triggerRef.current.getBoundingClientRect(), align, minMenuWidth, showSearch, options.length))
  }, [open, align, minMenuWidth, showSearch, options.length])

  useEffect(() => {
    if (!open) { setQuery(''); return }
    setHighlight(Math.max(0, options.findIndex((o) => o.value === value)))
    if (!showSearch) return
    const timer = window.setTimeout(() => searchRef.current?.focus(), 15)
    return () => window.clearTimeout(timer)
  }, [open, options, value, showSearch])

  const choose = useCallback((val: string) => { onChange(val); setOpen(false) }, [onChange])
  const toggleOpen = useCallback(() => {
    if (!open && triggerRef.current) {
      setPos(computePopoverPos(triggerRef.current.getBoundingClientRect(), align, minMenuWidth, showSearch, options.length))
    }
    setOpen((prev) => !prev)
  }, [open, align, minMenuWidth, showSearch, options.length])

  return {
    open, query, setQuery, highlight, setHighlight, pos, filtered,
    rootRef, triggerRef, popoverRef, searchRef, closeMenu, choose, toggleOpen,
  }
}

export const SelectMenu: React.FC<SelectMenuProps> = ({
  value,
  options,
  onChange,
  ariaLabel,
  prefix,
  searchableThreshold = 7,
  align = 'left',
  minMenuWidth = 220,
  className = '',
}) => {
  const showSearch = options.length >= searchableThreshold
  const selected = useMemo(() => options.find((o) => o.value === value) || options[0], [options, value])
  const m = useSelectMenuState({ value, options, onChange, showSearch, align, minMenuWidth })

  return (
    <div
      ref={m.rootRef}
      onKeyDown={(e) =>
        handleSelectKey(e, {
          open: m.open, filtered: m.filtered, highlight: m.highlight, onClose: m.closeMenu,
          onMove: (d) => m.setHighlight((h) => getNextHighlight(h, d, m.filtered.length)), onChoose: m.choose,
        })
      }
      className={`relative inline-block ${className}`}
    >
      <SelectTrigger triggerRef={m.triggerRef} open={m.open} selected={selected} ariaLabel={ariaLabel} prefix={prefix} onToggle={m.toggleOpen} />
      {m.open && m.pos && (
        <MenuPopover
          popoverRef={m.popoverRef} pos={m.pos} options={m.filtered} value={value}
          showSearch={showSearch} query={m.query} highlight={m.highlight} searchRef={m.searchRef}
          onQueryChange={(q) => { m.setQuery(q); m.setHighlight(0) }} onHover={m.setHighlight} onSelect={m.choose}
        />
      )}
    </div>
  )
}
