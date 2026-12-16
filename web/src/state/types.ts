// What the browser keeps in guest mode: docs/frontend/build-spec.md section 4, saved in localStorage by
// state/storage.ts. An issue is saved once the tenant confirms its problem (issues.ts, isListed).
import type { Analysis, Answers, Building } from '../api'

export type Home = {
  address: string
  apartment: string
  bbl: string
  building: Building
}

export type Evidence = {
  id: string
  taken_at: string | null
  location_match: boolean | null
  entered_date: string | null
  title: string
}

export type ThreadRole = 'tenant' | 'agent'

// What the chat shows. Payloads hold what the item needs to render again later (a question card keeps the
// questions it asked); the issue's current analysis is read from the issue, not copied into the thread.
export type ThreadItem = {
  role: ThreadRole
  kind: string
  payload: Record<string, unknown>
  at: string
}

export type Issue = {
  id: string
  problem_type: string | null // null until the first analysis names the problem
  title: string
  created_at: string
  // What the tenant typed to start the issue. Not in the section 4 sketch: a text report is followed up by
  // sending the same description back with the answers (docs/api.md, the text path).
  note?: string
  analysis: Analysis | null // the last /api/analyze response, cut to this issue's finding
  answers: Answers
  photo_ids: string[]
  evidence: Evidence[]
  letter: { text: string; sent: false | { date: string; method: string } } | null
  complaint_311: { text: string; number: string; filed_at: string } | null
  status: 'open' | 'fixed'
  fixed_at: string | null
  hpd_last_checked: string | null
  hpd_seen: string[]
  thread: ThreadItem[]
  sample?: boolean // the read-only sample case on the first visit
}

export type Store = {
  version: 1
  home: Home | null
  issues: Issue[]
}
