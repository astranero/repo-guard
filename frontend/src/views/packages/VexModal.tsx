import React from 'react'
import { Loader2, X } from 'lucide-react'
import type { SbomVuln } from '../../types'

export type VexStatusVal = 'not_affected' | 'affected' | 'under_investigation' | 'fixed'

const CISA_JUSTIFICATIONS = [
  { id: 'vulnerable_code_not_in_execute_path', label: 'Not in execute path', hint: 'Package is present, but vulnerable symbol is unreachable from app entrypoints.' },
  { id: 'component_not_present', label: 'Component not present', hint: 'Component is dev/build-only and excluded from shipped artifact.' },
  { id: 'vulnerable_code_not_present', label: 'Vulnerable code not present', hint: 'Vulnerable module/feature is compiled out or omitted.' },
  { id: 'vulnerable_code_cannot_be_controlled_by_adversary', label: 'Input not controllable', hint: 'Adversary cannot control input reaching the vulnerable code path.' },
  { id: 'inline_mitigations_already_exist', label: 'Inline mitigations exist', hint: 'Upstream validation, sandbox, or WAF neutralizes exploitation.' },
]

const REVIEW_HORIZONS = [30, 60, 90, 180] as const

interface VexModalProps {
  cveId: string
  vuln: SbomVuln
  status: VexStatusVal
  justification: string
  impact: string
  days: number
  saving: boolean
  onStatusChange: (s: VexStatusVal) => void
  onJustificationChange: (j: string) => void
  onImpactChange: (v: string) => void
  onDaysChange: (d: number) => void
  onClose: () => void
  onSubmit: (e: React.FormEvent) => void
}

const VEX_STATUS_OPTIONS: readonly VexStatusVal[] = ['not_affected', 'affected', 'under_investigation', 'fixed']

const VexStatusSelector: React.FC<{ status: VexStatusVal; onChange: (s: VexStatusVal) => void }> = ({
  status,
  onChange,
}) => (
  <div>
    <label className="block ui-label text-[var(--ink-2)] mb-1.5">VEX Status</label>
    <div className="grid grid-cols-2 sm:grid-cols-4 gap-1.5">
      {VEX_STATUS_OPTIONS.map((st) => (
        <button
          key={st}
          type="button"
          onClick={() => onChange(st)}
          className={`rounded-lg border px-2 py-1.5 text-[11px] ui-label cursor-pointer ${
            status === st ? 'border-indigo-500 bg-indigo-500/15 text-indigo-400' : 'rg-divider text-[var(--ink-2)] hover:bg-[var(--l2)]'
          }`}
        >
          {st.replace('_', ' ')}
        </button>
      ))}
    </div>
  </div>
)

const CisaJustificationPicker: React.FC<{ justification: string; onChange: (j: string) => void }> = ({
  justification,
  onChange,
}) => (
  <div>
    <label className="block ui-label text-[var(--ink-2)] mb-1.5">CISA Justification (Ordered by Cheapest Evidence)</label>
    <div className="space-y-1.5">
      {CISA_JUSTIFICATIONS.map((j) => (
        <button
          key={j.id}
          type="button"
          onClick={() => onChange(j.id)}
          className={`w-full rounded-xl border p-2.5 text-left cursor-pointer ${
            justification === j.id ? 'border-indigo-500/60 bg-indigo-500/10' : 'rg-divider hover:bg-[var(--l2)]'
          }`}
        >
          <div className="ui-label text-[var(--ink-1)]">{j.label}</div>
          <div className="text-[11px] text-[var(--ink-3)]">{j.hint}</div>
        </button>
      ))}
    </div>
  </div>
)

const ReviewHorizonSelector: React.FC<{ days: number; onChange: (d: number) => void }> = ({ days, onChange }) => (
  <div className="flex flex-wrap items-center justify-between gap-2">
    <span className="text-[var(--ink-3)]">Validity Review Horizon</span>
    <div className="inline-flex rounded-lg border rg-divider bg-[var(--l0)] p-0.5">
      {REVIEW_HORIZONS.map((d) => (
        <button
          key={d}
          type="button"
          onClick={() => onChange(d)}
          className={`rounded-md px-2.5 py-1 text-[11px] ui-label tnum cursor-pointer ${
            days === d ? 'bg-indigo-600 text-white' : 'text-[var(--ink-2)] hover:text-[var(--ink-1)]'
          }`}
        >
          {d}d
        </button>
      ))}
    </div>
  </div>
)

export const VexModal: React.FC<VexModalProps> = ({
  cveId, vuln, status, justification, impact, days, saving,
  onStatusChange, onJustificationChange, onImpactChange, onDaysChange, onClose, onSubmit,
}) => (
  <div
    className="fixed inset-0 z-50 flex items-start justify-center bg-black/60 backdrop-blur-sm px-4 pt-12 pb-8"
    onClick={(e) => { if (e.target === e.currentTarget) onClose() }}
    role="dialog"
    aria-modal="true"
    aria-label="Write OpenVEX 0.2.0 attestation"
  >
    <form
      onSubmit={onSubmit}
      className="w-full max-w-[520px] rounded-2xl border border-[var(--hairline-strong)] bg-[var(--l1)] shadow-2xl overflow-hidden animate-fade-up"
    >
      <div className="flex items-center justify-between border-b rg-divider px-5 py-3.5">
        <div>
          <h3 className="text-sm ui-strong text-[var(--ink-1)]">Living OpenVEX 0.2.0 Attestation</h3>
          <p className="text-xs font-mono text-[var(--ink-3)]">{cveId} · {vuln.name} {vuln.version}</p>
        </div>
        <button type="button" onClick={onClose} className="h-7 w-7 inline-flex items-center justify-center rounded-lg text-[var(--ink-3)] hover:bg-[var(--l2)] cursor-pointer">
          <X className="h-4 w-4" />
        </button>
      </div>

      <div className="p-5 space-y-4 text-xs">
        <VexStatusSelector status={status} onChange={onStatusChange} />
        {status === 'not_affected' && <CisaJustificationPicker justification={justification} onChange={onJustificationChange} />}
        <div>
          <label className="block ui-label text-[var(--ink-2)] mb-1">Impact / Rationale Statement</label>
          <textarea
            rows={2}
            value={impact}
            onChange={(e) => onImpactChange(e.target.value)}
            placeholder="Document why this product is or is not impacted…"
            className="w-full rounded-lg border rg-divider bg-[var(--l0)] p-2.5 text-xs text-[var(--ink-1)] placeholder:text-[var(--ink-3)] focus:border-indigo-500/60 focus:outline-none"
          />
        </div>
        <ReviewHorizonSelector days={days} onChange={onDaysChange} />
      </div>

      <div className="flex items-center justify-between border-t rg-divider bg-[var(--l2)] px-5 py-3">
        <span className="font-mono text-[10.5px] text-[var(--ink-3)]">Writes atomically to .repo-guard/vex.openvex.json</span>
        <button type="submit" disabled={saving} className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 text-xs font-semibold text-white hover:bg-indigo-500 disabled:opacity-50 cursor-pointer">
          {saving && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
          Save OpenVEX Statement
        </button>
      </div>
    </form>
  </div>
)
