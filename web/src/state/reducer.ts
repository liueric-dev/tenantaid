// Every change to the browser's record goes through here; StoreProvider saves the result (state/storage.ts).
import type { Answers, Analysis } from '../api'
import type { Home, Issue, Store, ThreadItem } from './types'

export type Action =
  | { type: 'add_issue'; issue: Issue }
  | { type: 'post'; issueId: string; item: ThreadItem }
  | { type: 'patch_item'; issueId: string; index: number; payload: Record<string, unknown> }
  | { type: 'set_analysis'; issueId: string; analysis: Analysis; answers?: Answers }
  | { type: 'update_issue'; issueId: string; patch: Partial<Issue> }
  | { type: 'set_home'; home: Home | null }
  | { type: 'mark_fixed'; issueId: string; at: string }
  | { type: 'reopen'; issueId: string }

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

export const item = (role: ThreadItem['role'], kind: string, payload: Record<string, unknown> = {}): ThreadItem => ({
  role,
  kind,
  payload,
  at: new Date().toISOString(),
})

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
  }
}
