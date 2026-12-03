import { STATUS } from '../labels'

export function StatusBadge({ status }: { status: string }) {
  if (!status) return null
  const s = STATUS[status] ?? { label: status, tone: 'plain' as const }
  return <span className={`chip ${s.tone}`}>{s.label}</span>
}

export function Chip({ children }: { children: React.ReactNode }) {
  return <span className="chip">{children}</span>
}
