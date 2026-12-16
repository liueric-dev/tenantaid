// Every change to the browser's record goes through here; StoreProvider saves the result (state/storage.ts).
import type { Answers, Analysis, EvidenceCopy } from '../api'
import type { Evidence, Home, Issue, Store, ThreadItem } from './types'

export type Action =
  | { type: 'add_issue'; issue: Issue }
  | { type: 'post'; issueId: string; item: ThreadItem }
  | { type: 'patch_item'; issueId: string; index: number; payload: Record<string, unknown> }
  | { type: 'set_analysis'; issueId: string; analysis: Analysis; answers?: Answers }
  | { type: 'update_issue'; issueId: string; patch: Partial<Issue> }
  | { type: 'set_home'; home: Home | null }
  | { type: 'mark_fixed'; issueId: string; at: string }
  | { type: 'reopen'; issueId: string }
  | { type: 'merge_saved'; saved: Store } // another tab saved the record
  | { type: 'add_evidence'; issueId: string; copy: EvidenceCopy } // titled "Photo N" in the order added
  | { type: 'patch_evidence'; issueId: string; evidenceId: string; patch: Partial<Pick<Evidence, 'title' | 'entered_date'>> }

export const emptyStore: Store = { version: 1, home: null, issues: [] }

export function newIssue(fields: Partial<Issue> & { id: string }): Issue {
  return {
    problem_type: null,
    title: 'New issue',
    created_at: new Date().toISOString(),
    analysis: null,
    answers: {},
    photo_ids: [],
    evidence: [],
    letter: null,
    complaint_311: null,
    status: 'open',
    fixed_at: null,
    hpd_last_checked: null,
    hpd_seen: [],
    thread: [],
    ...fields,
  }
}

export const toEvidence = (c: EvidenceCopy, n: number): Evidence => ({
  id: c.id,
  taken_at: c.taken_at,
  location_match: c.location_match,
  entered_date: null,
  title: `Photo ${n}`,
  camera: c.camera,
})

export const item = (role: ThreadItem['role'], kind: string, payload: Record<string, unknown> = {}): ThreadItem => ({
  role,
  kind,
  payload,
  at: new Date().toISOString(),
})

// One order for issues everywhere they are saved, so two tabs holding the same issues save the same text.
export const inOrder = (issues: Issue[]) =>
  [...issues].sort((a, b) => a.created_at.localeCompare(b.created_at) || a.id.localeCompare(b.id))

// Another tab saved the record. Every issue from either side is kept (the app never deletes one). For an issue in
// both, the one further along wins: its thread only grows. At the same length the other tab's wins, since it
// saved last (a fix or a reopen adds nothing to the thread). Its home wins too, unless it has none yet.
export function mergeSaved(mine: Store, saved: Store): Store {
  const byId = new Map(mine.issues.map((i) => [i.id, i]))
  for (const theirs of saved.issues) {
    const own = byId.get(theirs.id)
    if (!own || theirs.thread.length >= own.thread.length) byId.set(theirs.id, theirs)
  }
  return { version: 1, home: saved.home ?? mine.home, issues: inOrder([...byId.values()]) }
}

function mapIssue(store: Store, id: string, fn: (i: Issue) => Issue): Store {
  return { ...store, issues: store.issues.map((i) => (i.id === id ? fn(i) : i)) }
}

export function reducer(store: Store, action: Action): Store {
  switch (action.type) {
    case 'add_issue':
      return { ...store, issues: [...store.issues, action.issue] }
    case 'post':
      return mapIssue(store, action.issueId, (i) => ({ ...i, thread: [...i.thread, action.item] }))
    case 'patch_item':
      return mapIssue(store, action.issueId, (i) => ({
        ...i,
        thread: i.thread.map((t, n) => (n === action.index ? { ...t, payload: { ...t.payload, ...action.payload } } : t)),
      }))
    case 'set_analysis':
      return mapIssue(store, action.issueId, (i) => ({
        ...i,
        analysis: action.analysis,
        answers: action.answers ?? i.answers,
      }))
    case 'update_issue':
      return mapIssue(store, action.issueId, (i) => ({ ...i, ...action.patch }))
    case 'set_home':
      return { ...store, home: action.home }
    case 'mark_fixed':
      return mapIssue(store, action.issueId, (i) => ({ ...i, status: 'fixed', fixed_at: action.at }))
    case 'reopen':
      return mapIssue(store, action.issueId, (i) => ({ ...i, status: 'open', fixed_at: null }))
    case 'merge_saved':
      return mergeSaved(store, action.saved)
    case 'add_evidence':
      return mapIssue(store, action.issueId, (i) =>
        i.evidence.some((e) => e.id === action.copy.id) ? i : { ...i, evidence: [...i.evidence, toEvidence(action.copy, i.evidence.length + 1)] },
      )
    case 'patch_evidence':
      return mapIssue(store, action.issueId, (i) => ({
        ...i,
        evidence: i.evidence.map((e) => (e.id === action.evidenceId ? { ...e, ...action.patch } : e)),
      }))
  }
}
