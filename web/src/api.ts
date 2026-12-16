// The TenantAid API, typed from docs/api.md and docs/sample-response.json.
// VITE_API_BASE is empty when one container serves the app and the API (same origin), or the API's URL when the
// frontend is hosted on its own (then that origin must be in the API's ALLOWED_ORIGINS).
const BASE = (import.meta.env.VITE_API_BASE as string | undefined)?.replace(/\/$/, '') ?? ''

export const apiUrl = (path: string) => (path.startsWith('http') ? path : BASE + path)

export type Outcome =
  | 'violation'
  | 'inspector_decides'
  | 'not_landlord_responsibility'
  | 'no_violation'
  | 'not_settled'
  | 'needs_answer'

export type Question = {
  fact: string
  question: string
  type: 'bool' | 'number' | 'enum' | string
  options: string[] | null
}

export type Citation = {
  section_id: string
  citation: string
  quote: string
  supports: string
  source_url?: string
  support?: boolean | null
}

export type NextStep = {
  code: string
  title: string
  path?: string
  who?: string
  how?: string
  when?: string
  detail?: string | Record<string, string>
}

export type PossibleOutcome = {
  rule_id: string
  scenario: string
  class: string | null
  class_options: string | null
  deadline_text: string | null
}

export type Finding = {
  problem_type: string
  title: string
  description: string
  where: string
  outcome: Outcome
  rule_id: string | null
  scenario?: string
  class?: string | null
  class_options?: string[] | null
  class_meaning?: string | null
  deadline?: { value: number | null; unit: string | null; text: string; starts: string } | null
  certainty?: string
  hpd_order?: string | null
  facts_used: { name: string; label: string; value: unknown; source: string }[]
  questions: Question[]
  possible_outcomes?: PossibleOutcome[]
  retake_request?: string | null
  citations: Citation[]
  citations_unsupported?: number
  explanation: {
    summary: string
    landlord_duties: string
    tenant_rights: string
    tenant_responsibilities: string
  } | null
  next_steps: NextStep[]
  // video only
  time_s?: number
  frames_confirming?: number
  frame?: { url: string } | null
}

export type Violation = {
  class: string
  order: string
  date: string
  apartment: string | null
  status: string
  description: string
}

export type Building = {
  address: string
  bbl: string
  year_built: number | null
  units_res: number | null
  building_kind: string | null
  rent_stabilized: boolean | null
  hpd_registered?: boolean
  owner?: string | null
  // The first managing agent with an address on HPD's registration; the letter's default mailing address (Task 017)
  managing_agent?: { name: string; address: string } | null
  open_violations?: { total: number; by_class: Record<string, number>; recent: Violation[] }
}

export type PhotoQuality = {
  scores: Record<string, boolean>
  good_for_evidence: boolean
  retake_requests: string[]
}

export type SafetyKind = 'crisis' | 'threat' | 'lockout'

// An evidence copy (Task 016): kept with its date, place and camera, never sent to the model. `taken_at` is the
// phone's clock time as written in the photo; `location_match` is null when the photo or the address has no position.
export type EvidenceCopy = {
  id: string
  url: string
  thumb_url: string
  taken_at: string | null
  camera: string | null
  location_match: boolean | null
}

export const evidenceUrl = (id: string) => apiUrl(`/api/evidence/${encodeURIComponent(id)}`)
export const evidenceThumbUrl = (id: string) => apiUrl(`/api/evidence/${encodeURIComponent(id)}/thumb`)

export type Analysis = {
  status: string
  photo: { id: string; url?: string } | null // null for a typed report or a problem the tenant picked
  evidence?: EvidenceCopy | null // the evidence copy of a photo uploaded with this request
  safety?: { kind: SafetyKind; message: string } | null
  media_type?: 'photo' | 'video'
  timings?: Record<string, number>
  nothing_found: boolean
  building: Building | null
  building_error?: string | null
  findings: Finding[]
  photo_quality: PhotoQuality | null
  out_of_scope: { description: string; tenant_responsibility?: boolean } | null
  facts_from_description?: Record<string, unknown> // facts read from the tenant's own words
  from_cache?: boolean
  cache_note?: string
  [key: string]: unknown
}

export type Answers = Record<string, boolean | number | string>

export class ApiError extends Error {
  status: number
  retryAfter: number | null
  constructor(status: number, message: string, retryAfter: number | null = null) {
    super(message)
    this.status = status
    this.retryAfter = retryAfter
  }
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(apiUrl(path), init)
  } catch (e) {
    if (e instanceof DOMException && e.name === 'AbortError') throw e
    throw new ApiError(0, "TenantAid couldn't be reached. Check your connection and try again.")
  }
  if (!res.ok) {
    let detail = ''
    try {
      const body = await res.json()
      detail = typeof body.detail === 'string' ? body.detail : ''
    } catch {
      /* not JSON */
    }
    const retry = res.headers.get('Retry-After')
    throw new ApiError(res.status, detail || fallbackMessage(res.status), retry ? Number(retry) : null)
  }
  return res.json() as Promise<T>
}

function fallbackMessage(status: number) {
  if (status === 429) return "You've reached the limit for now. Try again later."
  if (status === 503) return "The city's records or the model didn't answer. Try again in a minute."
  if (status === 413) return 'That request is too large.'
  if (status === 415) return "That file isn't a photo or a video."
  return 'Something went wrong on our side. Try again.'
}

const json = (body: unknown): RequestInit => ({
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
})

export type AnalyzeInput = {
  file?: File
  photoId?: string
  problemType?: string // a problem the tenant picked: no model call
  address?: string
  answers?: Answers
  note?: string
  explain?: boolean
  signal?: AbortSignal
}

export function analyze(input: AnalyzeInput): Promise<Analysis> {
  const form = new FormData()
  if (input.file) form.append('photo', input.file)
  if (input.photoId) form.append('photo_id', input.photoId)
  if (input.problemType) form.append('problem_type', input.problemType)
  if (input.address) form.append('address', input.address)
  if (input.answers && Object.keys(input.answers).length) form.append('answers', JSON.stringify(input.answers))
  if (input.note) form.append('note', input.note)
  form.append('explain', String(input.explain ?? false))
  return call<Analysis>('/api/analyze', { method: 'POST', body: form, signal: input.signal })
}

// A photo kept as evidence for an issue that's already known: no model call (Task 016).
export function addEvidence(file: File, address?: string, signal?: AbortSignal): Promise<EvidenceCopy> {
  const form = new FormData()
  form.append('photo', file)
  if (address) form.append('address', address)
  return call<EvidenceCopy>('/api/evidence', { method: 'POST', body: form, signal })
}

export const explain = (analysis: Analysis) => call<Analysis>('/api/explain', json({ analysis }))

export const lookupBuilding = (address: string) =>
  call<Building>(`/api/building?address=${encodeURIComponent(address)}`)

export type Article311 = { problem_type: string; title: string; url: string }
export type Letter = { letter: string; complaint_311: string; notes: string[] | string; articles_311?: Article311[] }
// Drafted by code, no model call. Without a mailing address the API uses the building's managing agent (Task 017).
export type LetterInput = { tenant_name?: string; apartment?: string; availability?: string; mailing_address?: string; fix_by?: string }
export const draftLetter = (analysis: Analysis, input: LetterInput = {}) =>
  call<Letter>('/api/letter', json({ analysis, ...input }))

export const startCaseFile = (analysis: Analysis, apartment: string) =>
  call<{ case_id: string }>('/api/case-file', json({ analysis, apartment }))

export type CaseFile = { case_id: string; status: 'in_progress' | 'completed' | 'failed'; markdown: string | null }
export const getCaseFile = (id: string) => call<CaseFile>(`/api/case-file/${encodeURIComponent(id)}`)

export type ChatTurn = { q: string; a: string; citations?: Citation[]; covered?: boolean }
export const ask = (question: string, analysis: Analysis | null, history: ChatTurn[]) =>
  call<{ answer: string; citations: Citation[]; covered: boolean }>(
    '/api/ask',
    json({ question, analysis, history: history.map(({ q, a }) => ({ q, a })) }),
  )

// Copy for the analysis states, kept with the types so every screen says the same thing.
export const CLASS_NAME: Record<string, string> = {
  A: 'Non-hazardous',
  B: 'Hazardous',
  C: 'Immediately hazardous',
}

export const ENUM_LABELS: Record<string, string> = {
  roach: 'Cockroaches',
  mouse: 'Mice',
  rat: 'Rats',
  bedbug: 'Bedbugs',
  other: 'Something else',
  smoke: 'Smoke detector',
  CO: 'Carbon monoxide detector',
  not_tenant: 'No',
  occupant: 'Yes, someone in my household',
  roof: 'The roof',
  pipe: 'A pipe',
  A: 'Yes, class A',
  B: 'Yes, class B',
}

export const BUILDING_KIND: Record<string, string> = {
  multiple_dwelling: 'Apartment building (3+ units)',
  one_two_family: 'One- or two-family house',
  nycha: 'NYCHA public housing',
}
