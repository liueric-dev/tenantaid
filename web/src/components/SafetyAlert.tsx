import { Phone } from 'lucide-react'
import type { SafetyKind } from '../api'

// Component 19 (basic until build step 7): the API's fixed message, never model text, with the calls it names.
export function SafetyAlert({ kind, message }: { kind: SafetyKind; message: string }) {
  const calls = kind === 'crisis' ? [['988', 'Call or text 988'], ['911', 'Call 911']] : kind === 'lockout' ? [['911', 'Call 911'], ['311', 'Call 311']] : [['911', 'Call 911']]
  return (
    <div role="alert" className="flex flex-col gap-3 rounded-xl border border-red-border bg-class-c-tint p-4">
      <p className="text-[15px] leading-normal text-ink">{message}</p>
      <div className="flex flex-wrap gap-2">
        {calls.map(([n, label]) => (
          <a key={n} href={`tel:${n}`} className="inline-flex min-h-11 items-center gap-2 rounded-[22px] bg-class-c px-4 text-sm font-semibold text-sheet">
            <Phone size={16} aria-hidden /> {label}
          </a>
        ))}
      </div>
    </div>
  )
}
