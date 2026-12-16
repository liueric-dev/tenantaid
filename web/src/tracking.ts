// What the tenant has done about an issue (build-spec components 14–15, Tracking.dc.html; Task 017): the timeline's
// steps and the line on "Your issues". Pure, so it can be tested. Dates the tenant enters are kept as YYYY-MM-DD and
// read as local days. No expected dates: escalation timings wait for research (build-spec §7).
import { TIMELINE } from './copy'
import { findingOf } from './issues'
import type { Issue } from './state/types'

// The outcomes the API drafts a letter for (letter.REPORTABLE).
const REPORTABLE = new Set(['violation', 'inspector_decides', 'not_settled'])

// Which of the two steps the issue offers. The letter, for every condition the landlord must repair: HPD, 311 and
// the court say to tell the landlord first, for any repair, though 33 matrix rows lack step A1 (Task 020). 311, by
// the finding's step A2.
export function actions(issue: Issue): { letter: boolean; report311: boolean } {
  const f = findingOf(issue)
  if (!f || !REPORTABLE.has(f.outcome)) return { letter: false, report311: false }
  return { letter: true, report311: f.next_steps.some((s) => s.code === 'A2') }
}

export const localDay = (ymd: string) => {
  const [y, m, d] = ymd.split('-').map(Number)
  return new Date(y, m - 1, d)
}

// Today as the date input writes it.
export function todayYmd(now = new Date()): string {
  const p = (n: number) => String(n).padStart(2, '0')
  return `${now.getFullYear()}-${p(now.getMonth() + 1)}-${p(now.getDate())}`
}

export const dayLabel = (ymd: string) => localDay(ymd).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })

// Whole days from a date the tenant entered to today, never below zero.
export function daysSince(ymd: string, now = new Date()): number {
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate())
  return Math.max(0, Math.round((today.getTime() - localDay(ymd).getTime()) / 86_400_000))
}

export const isTracked = (issue: Issue) => Boolean(issue.letter || issue.complaint_311?.filed_at)

export type Step = { key: string; title: string; detail?: string; state: 'done' | 'now' | 'todo'; addNumber?: boolean }

// The steps the finding offers, in the sources' order: the landlord, 311, HPD's inspection, then Housing Court.
// "Now" is on waiting once 311 has it; before that, on the first of the letter and 311 not yet done.
export function timeline(issue: Issue, now = new Date()): Step[] {
  const can = actions(issue)
  const sent = issue.letter?.sent || null
  const filed = issue.complaint_311?.filed_at ?? null
  const steps: Step[] = []
  if (can.letter)
    steps.push({
      key: 'letter',
      title: TIMELINE.letter,
      detail: sent ? `${dayLabel(sent.date)}, ${sent.method.toLowerCase()}` : issue.letter ? TIMELINE.letterNotSent : TIMELINE.letterNotWritten,
      state: sent ? 'done' : 'todo',
    })
  if (can.report311) {
    const number = issue.complaint_311?.number.trim()
    steps.push({
      key: '311',
      title: filed ? TIMELINE.reported : TIMELINE.report,
      detail: filed ? [dayLabel(filed), number || TIMELINE.addNumber].join(' · ') : TIMELINE.notReported,
      state: filed ? 'done' : 'todo',
      addNumber: Boolean(filed && !number),
    })
    steps.push({ key: 'waiting', title: TIMELINE.waiting, detail: filed ? TIMELINE.daysSince(daysSince(filed, now)) : undefined, state: 'todo' })
  }
  const nowKey = filed && can.report311 ? 'waiting' : steps.find((s) => s.state === 'todo')?.key
  for (const s of steps) if (s.key === nowKey) s.state = 'now'
  if (issue.analysis?.findings[0]?.next_steps.some((s) => s.code === 'A6'))
    steps.push({ key: 'court', title: TIMELINE.court, detail: TIMELINE.courtDetail, state: 'todo' })
  return steps
}

export type Tracking = { line: string; next?: { text: string; tone: 'action' | 'waiting' } }

// The row's line once the tenant has recorded something; null before, so the row keeps the notice's line.
export function rowTracking(issue: Issue, now = new Date()): Tracking | null {
  const filed = issue.complaint_311?.filed_at
  if (filed) return { line: TIMELINE.daysSince(daysSince(filed, now)), next: { text: 'Next: waiting for HPD to inspect', tone: 'waiting' } }
  const sent = issue.letter?.sent
  if (sent)
    return {
      line: `Letter sent ${dayLabel(sent.date)}`,
      next: actions(issue).report311 ? { text: 'Next: report it to 311', tone: 'action' } : undefined,
    }
  return null
}

// The managing agent as the API writes it in the letter when no address is sent (letter._mailing_line).
export const agentLine = (agent: { name: string; address: string }) => `${agent.name}, ${agent.address}`
