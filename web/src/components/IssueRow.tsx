import { ChevronRight, CircleMinus, House } from 'lucide-react'
import { findingOf, issueTitle, rowStatus } from '../issues'
import type { Issue } from '../state/types'
import { ClassMark, ClassOptions, NeutralMark } from './notice/ClassMark'

// The issue's mark, as on its notice card, at the row's size. The letter is always there with the colour.
function RowMark({ issue }: { issue: Issue }) {
  const f = findingOf(issue)
  if (f?.outcome === 'violation' && f.class) return <ClassMark cls={f.class} compact />
  if (f?.outcome === 'inspector_decides') return <ClassOptions classes={f.class_options ?? []} compact />
  if (f?.outcome === 'no_violation')
    return (
      <NeutralMark tone="stamp" compact>
        <CircleMinus size={20} aria-hidden />
      </NeutralMark>
    )
  if (f?.outcome === 'not_landlord_responsibility')
    return (
      <NeutralMark compact>
        <House size={20} aria-hidden />
      </NeutralMark>
    )
  return <NeutralMark compact>?</NeutralMark>
}

const NEXT_TONE = { action: 'bg-amber-tint text-amber-text', waiting: 'bg-[#e8ecea] text-ink-2' }

// Component 16: one open issue on "Your issues". `compact`: the link card in a thread (SeveralProblems.dc.html),
// without the "Next:" strip.
export function IssueRow({ issue, onOpen, compact = false }: { issue: Issue; onOpen: () => void; compact?: boolean }) {
  const s = rowStatus(issue)
  return (
    <button
      type="button"
      onClick={onOpen}
      className={`block w-full overflow-hidden border border-rule bg-sheet text-left hover:border-control ${
        compact ? 'rounded-xl' : 'rounded-[14px]'
      }`}
    >
      <span className={`flex items-center gap-3 ${compact ? 'px-3.5 py-3' : 'px-4 py-3.5'}`}>
        <RowMark issue={issue} />
        <span className="min-w-0 flex-1">
          <span className={`block font-bold ${compact ? 'text-[15px]' : 'text-base'}`}>{issueTitle(issue)}</span>
          {s.line && <span className="mt-0.5 block text-[13px] text-ink-muted">{s.line}</span>}
        </span>
        <ChevronRight size={18} aria-hidden className="flex-none text-control" />
      </span>
      {!compact && s.next && (
        <span className={`block px-4 py-2.5 text-[13px] font-semibold ${NEXT_TONE[s.next.tone]}`}>{s.next.text}</span>
      )}
    </button>
  )
}

// A fixed issue: muted, with when it was fixed and a way to reopen it (IssueLife.dc.html).
export function FixedRow({ issue, onOpen, onReopen }: { issue: Issue; onOpen: () => void; onReopen: () => void }) {
  return (
    <div className="flex items-center gap-2 rounded-[14px] border border-rule-soft py-1 pr-3 pl-1">
      <button type="button" onClick={onOpen} className="min-h-11 min-w-0 flex-1 rounded-[10px] px-3 py-2 text-left">
        <span className="block text-[15px] font-semibold text-ink-soft">{issueTitle(issue)}</span>
        <span className="mt-0.5 block text-[13px] text-[#55656e]">{rowStatus(issue).line}</span>
      </button>
      <button
        type="button"
        onClick={onReopen}
        className="min-h-11 flex-none rounded-[22px] border border-control bg-sheet px-4 text-sm hover:border-ink"
      >
        Reopen
      </button>
    </div>
  )
}
