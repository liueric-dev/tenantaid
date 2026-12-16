// Component 15: where the issue stands, from what the tenant recorded (Tracking.dc.html; Task 017). Steps done, the
// one now, and what comes next. No expected dates: escalation timings wait for research (build-spec §7).
import { Check } from 'lucide-react'
import { LEGAL_HELP, TIMELINE } from '../copy'
import type { Issue } from '../state/types'
import { timeline } from '../tracking'

// `onOpen(at311)`: to the letter page, at its 311 section when the 311 number is what's missing.
export function Timeline({ issue, onOpen }: { issue: Issue; onOpen: (at311: boolean) => void }) {
  const steps = timeline(issue)
  if (!steps.length) return null
  const addNumber = steps.some((s) => s.addNumber)
  return (
    <section aria-label={TIMELINE.title} className="flex flex-col gap-3 rounded-xl border border-rule bg-sheet p-4">
      <h2 className="text-[17px] font-bold">{TIMELINE.title}</h2>
      <ol className="flex flex-col">
        {steps.map((s, n) => (
          <li key={s.key} className="relative flex gap-3 pb-3.5 last:pb-0">
            {n < steps.length - 1 && <span aria-hidden className="absolute top-6 bottom-0 left-[11px] w-0.5 bg-rule-soft" />}
            <span
              aria-hidden
              className={`relative z-10 flex size-6 flex-none items-center justify-center rounded-full border-2 ${
                s.state === 'done' ? 'border-stamp bg-stamp text-sheet' : s.state === 'now' ? 'border-stamp bg-sheet' : 'border-control bg-sheet'
              }`}
            >
              {s.state === 'done' && <Check size={14} strokeWidth={3} />}
              {s.state === 'now' && <span className="size-2.5 rounded-full bg-stamp" />}
            </span>
            <div className="min-w-0 flex-1">
              <p className={`flex flex-wrap items-center gap-2 text-[15px] ${s.state === 'todo' ? 'text-ink-soft' : 'font-semibold'}`}>
                <span className="sr-only">{s.state === 'done' ? 'Done: ' : s.state === 'todo' ? 'Not yet: ' : ''}</span>
                {s.title}
                {s.state === 'now' && (
                  <span className="rounded-full bg-amber-tint px-2 py-0.5 text-xs font-bold text-amber-text">{TIMELINE.now}</span>
                )}
              </p>
              {s.detail && <p className="text-[13px] text-ink-muted">{s.detail}</p>}
              {s.key === 'court' && <p className="mt-1 text-[13px] leading-normal text-ink-soft">{LEGAL_HELP}</p>}
            </div>
          </li>
        ))}
      </ol>
      <button
        type="button"
        onClick={() => onOpen(addNumber)}
        className="min-h-11 self-start rounded-[22px] border border-control bg-sheet px-4 text-sm hover:border-ink"
      >
        {addNumber ? TIMELINE.addNumber : TIMELINE.open}
      </button>
    </section>
  )
}
