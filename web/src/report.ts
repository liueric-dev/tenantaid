// Pure steps of the report flow, kept apart from React so they can be tested.
import type { Analysis, AnalyzeInput, Finding } from './api'
import type { Issue } from './state/types'

// A message that ends in a question mark goes to the chat; anything else is a description to check. Build step 7
// replaces this with the chat's own `action` (decisions.md).
export const looksLikeQuestion = (text: string) => /\?\s*$/.test(text)

// An issue keeps the analysis cut to its own finding (build-spec section 4).
export const forIssue = (a: Analysis, f: Finding): Analysis => ({ ...a, findings: [f] })

// One issue per problem found. The API returns a problem once, but a repeat would make a duplicate issue.
export function splitFindings(a: Analysis): Part[] {
  const seen = new Set<string>()
  return a.findings
    .filter((f) => !seen.has(f.problem_type) && seen.add(f.problem_type))
    .map((f) => ({ type: f.problem_type, analysis: forIssue(a, f) }))
}

// A follow-up for one issue reads back that issue's problem from the full response.
export const findingFor = (a: Analysis, type: string | null): Finding | null =>
  a.findings.find((f) => f.problem_type === type) ?? null

export type Part = { type: string; analysis: Analysis }
export type Settled =
  | { kind: 'none' } // the tenant said no to every problem
  | { kind: 'one'; part: Part }
  | { kind: 'address' } // ask for the address once, in this thread, before the issues split
  | { kind: 'split'; head: Part; rest: Part[] }

// After the answers to a card with several problems (SeveralProblems.dc.html): an issue for each problem the tenant
// confirmed. This thread keeps the first; the rest open as new issues. `needAddress`: no home saved and the tenant
// hasn't chosen to go on without one.
export function settleSeveral(a: Analysis, needAddress: boolean): Settled {
  const parts = splitFindings(a)
  if (!parts.length) return { kind: 'none' }
  if (parts.length === 1) return { kind: 'one', part: parts[0] }
  if (needAddress && !a.building && parts.some((p) => p.analysis.findings[0].outcome !== 'needs_answer')) return { kind: 'address' }
  const [head, ...rest] = parts
  return { kind: 'split', head, rest }
}

// What a follow-up sends back to say which report it continues: the description, the photo, or the problem the
// tenant picked. A description typed after a photo found nothing wins over the photo.
export function reportOf(issue: Pick<Issue, 'note' | 'photo_ids' | 'problem_type'>): Pick<AnalyzeInput, 'note' | 'photoId' | 'problemType'> {
  if (issue.note) return { note: issue.note }
  if (issue.photo_ids.length) return { photoId: issue.photo_ids[0] }
  return { problemType: issue.problem_type ?? undefined }
}
