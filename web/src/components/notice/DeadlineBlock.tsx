import type { Finding } from '../../api'
import { deadlinesByClass, plainDeadline } from '../../deadline'
import { CLASS_ON_NOTICE } from '../../copy'

// The deadline set large, in the glossary's words. "30 days" is the big part; the rest says when the clock starts.
export function DeadlineBlock({ deadline }: { deadline: Finding['deadline'] }) {
  const d = plainDeadline(deadline)
  if (!d) return null
  const m = d.headline.match(/^(\d+ (?:days|hours)) (.+)$/)
  return (
    <div className="mx-4 border-t border-[#e3e9e5] py-3">
      {m ? (
        <div className="flex items-baseline gap-3.5">
          <span className="flex-none text-[36px] leading-none font-extrabold tracking-[-0.03em] whitespace-nowrap">{m[1]}</span>
          <span className="text-[13px] leading-snug text-ink-soft">{m[2]}</span>
        </div>
      ) : (
        <div className="text-2xl font-extrabold tracking-[-0.02em]">{d.headline}</div>
      )}
      {d.detail && <p className="mt-1 text-sm leading-[1.45] text-ink-soft">{d.detail}</p>}
    </div>
  )
}

export function DeadlinesByClass({ text, classes }: { text?: string; classes: string[] }) {
  const rows = deadlinesByClass(text, classes)
  if (!rows.length) return null
  return (
    <div className="mx-4 flex flex-col gap-1.5 border-t border-[#e3e9e5] py-3 text-sm">
      <div className="text-[13px] font-bold text-ink-muted">Time to fix, from HPD's notice</div>
      {rows.map((r) => (
        <div key={r.cls} className="flex justify-between gap-3">
          <span>
            Class {r.cls}, {CLASS_ON_NOTICE[r.cls].toLowerCase()}
          </span>
          <span className="font-bold">{r.time}</span>
        </div>
      ))}
    </div>
  )
}
