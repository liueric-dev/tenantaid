// Pure steps of the report flow, kept apart from React so they can be tested.
import type { Analysis, Finding } from './api'

// A message that ends in a question mark goes to the chat; anything else is a description to check. Build step 7
// replaces this with the chat's own `action` (decisions.md).
export const looksLikeQuestion = (text: string) => /\?\s*$/.test(text)

// An issue keeps the analysis cut to its own finding (build-spec section 4).
export const forIssue = (a: Analysis, f: Finding): Analysis => ({ ...a, findings: [f] })

// One issue per problem found. The API returns a problem once, but a repeat would make a duplicate issue.
export function splitFindings(a: Analysis): { type: string; analysis: Analysis }[] {
  const seen = new Set<string>()
  return a.findings
    .filter((f) => !seen.has(f.problem_type) && seen.add(f.problem_type))
    .map((f) => ({ type: f.problem_type, analysis: forIssue(a, f) }))
}

// A follow-up for one issue reads back that issue's problem from the full response.
export const findingFor = (a: Analysis, type: string | null): Finding | null =>
  a.findings.find((f) => f.problem_type === type) ?? null
