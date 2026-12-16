// What the browser keeps in guest mode: docs/frontend/build-spec.md section 4, saved in localStorage by
// state/storage.ts. An issue is saved once the tenant confirms its problem (issues.ts, isListed).
import type { Analysis, Answers, Building } from '../api'

export type Home = {
  address: string
  apartment: string
  bbl: string
  building: Building
  // What the tenant typed in the letter form, so the next letter doesn't ask again (Task 019). Holds their name.
  letter_details?: LetterDetails
}

export type LetterDetails = { tenant_name: string; availability: string; mailing_address: string }

// A photo kept as evidence (Task 016). The copy is on the server under `id`; these are what the list shows.
export type Evidence = {
  id: string
  taken_at: string | null // from the photo: the phone's clock time
  location_match: boolean | null
  entered_date: string | null // what the tenant typed when the photo has no date
  title: string
  camera: string | null // "Apple iPhone 15" (beyond the section 4 sketch, approved Dec 16)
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
  photo_ids: string[] // the photo this issue was reported with, which follow-ups send back; empty for text or a pick
  evidence: Evidence[]
  // dates are YYYY-MM-DD, as typed; fix_by: the date the letter asks the repair by (Task 020)
  letter: { text: string; sent: false | { date: string; method: string }; fix_by?: string } | null
  // The 311 text arrives before the tenant reports it; filed_at stays null until they say they did (Task 017)
  // `article`: the 311 page to report it on (Task 019); absent in records saved before it, which use 311's home page
  complaint_311: { text: string; number: string; filed_at: string | null; article?: { title: string; url: string } | null } | null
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
