// The issues list (build-spec component 16): which issues it shows, in what order, and the line and "Next:" strip
// under each. Pure, so it can be tested; the words come from the notice card and the copy glossary.
import type { Finding } from './api'
import { scenarioTitle } from './copy'
import { plainDeadline } from './deadline'
import type { Issue } from './state/types'
import { rowTracking } from './tracking'

// The issue's own finding, once the analysis is about the issue's problem.
export function findingOf(issue: Issue): Finding | null {
  const f = issue.analysis?.findings[0]
  return f && issue.problem_type && f.problem_type === issue.problem_type ? f : null
}

// Only the tenant's yes confirms a problem (docs/api.md). A picked problem is a yes; so is an answer of yes to the
// confirmation, and a decided outcome can only follow one. A photo report waits for the yes like a description.
// Until then nothing is listed or saved.
export function isConfirmed(issue: Issue): boolean {
  if (!issue.problem_type) return false
  // picked with "Pick the problem yourself": no description and no photo to confirm
  if (issue.note === undefined && !issue.photo_ids.length) return true
  if (issue.answers[`confirm_${issue.problem_type}`] === true) return true
  const f = findingOf(issue)
  return Boolean(f && f.outcome !== 'needs_answer')
}

// The title on a row: the rule's scenario once decided ("Hot water below 120°F"), else the problem.
export const issueTitle = (issue: Issue) => scenarioTitle(findingOf(issue)?.scenario, issue.title)

// On "Your issues", and saved in the browser. The sample case is neither.
export const isListed = (issue: Issue) => !issue.sample && isConfirmed(issue)

const CLASS_RANK: Record<string, number> = { C: 0, B: 1, A: 2 }

// Lower is more urgent: class C, B, A, then a class HPD's inspector picks, then questions still open, then the rest.
export function urgency(issue: Issue): number {
  const f = findingOf(issue)
  if (!f) return 4
  if (f.outcome === 'violation' && f.class) return CLASS_RANK[f.class] ?? 3
  if (f.outcome === 'inspector_decides') return 3
  if (f.outcome === 'needs_answer') return 4
  return 5
}

// By urgency, then oldest first: an older issue has waited longer.
export const sortIssues = (issues: Issue[]) =>
  [...issues].sort((a, b) => urgency(a) - urgency(b) || a.created_at.localeCompare(b.created_at))

export const shortDate = (iso: string) => new Date(iso).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })

export type Next = { text: string; tone: 'action' | 'waiting' }
export type RowStatus = { line: string; next?: Next }

// The same words as the notice card's line for each outcome.
const OUTCOME_LINE: Record<string, string> = {
  inspector_decides: "HPD's inspector picks the class",
  no_violation: 'Not a violation right now',
  not_landlord_responsibility: 'Usually yours to fix',
  not_settled: "The law doesn't settle this one",
}

// The first thing the tenant can do about a violation, in the glossary's button words.
const NEXT_STEP: Record<string, string> = { A1: 'Next: draft the letter', A2: 'Next: report it to 311' }

const waitingOn = (issue: Issue, kind: string, done: string) => {
  const last = issue.thread.findLast((t) => t.kind === kind)
  return Boolean(last && !last.payload[done])
}

// Once the tenant records the letter or the 311 report, the row follows that ("5 days since your 311 complaint").
export function rowStatus(issue: Issue, now = new Date()): RowStatus {
  const f = findingOf(issue)
  const cls = f?.outcome === 'violation' ? f.class : null
  if (issue.status === 'fixed') {
    const when = issue.fixed_at ? `Fixed ${shortDate(issue.fixed_at)}` : 'Fixed'
    return { line: cls ? `${when} · was class ${cls}` : when }
  }
  if (!f || f.outcome === 'needs_answer' || waitingOn(issue, 'questions', 'answered'))
    return { line: `Started ${shortDate(issue.created_at)}`, next: { text: 'Next: answer a few more questions', tone: 'action' } }
  if (waitingOn(issue, 'address', 'done'))
    return { line: `Started ${shortDate(issue.created_at)}`, next: { text: 'Next: add your address', tone: 'action' } }

  const tracked = rowTracking(issue, now)
  if (tracked) return tracked
  const line = f.outcome === 'violation' ? (plainDeadline(f.deadline)?.headline ?? '') : (OUTCOME_LINE[f.outcome] ?? '')
  if (f.outcome !== 'violation' && f.outcome !== 'inspector_decides') return { line }
  const step = f.next_steps.find((s) => NEXT_STEP[s.code])
  return { line, next: step ? { text: NEXT_STEP[step.code], tone: 'action' } : undefined }
}
