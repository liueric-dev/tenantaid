import { describe, expect, it } from 'vitest'
import type { Analysis } from '../api'
import { emptyStore, item, mergeSaved, newIssue, reducer } from './reducer'
import { KEY, load, parseSaved, save, toSaved } from './storage'
import type { Home, Issue, Store } from './types'

function memory(initial: Record<string, string> = {}) {
  const data = { ...initial }
  return { data, getItem: (k: string) => data[k] ?? null, setItem: (k: string, v: string) => void (data[k] = v) }
}

const confirmed = newIssue({ id: 'a', note: 'mold', problem_type: 'mold', answers: { confirm_mold: true } })
const unconfirmed = newIssue({
  id: 'b',
  note: 'a leak',
  problem_type: 'leak',
  analysis: { findings: [{ problem_type: 'leak', outcome: 'needs_answer' }] } as unknown as Analysis,
})
const sample = newIssue({ id: 'c', sample: true, problem_type: 'heat-hot-water' })
const store: Store = { version: 1, home: null, issues: [confirmed, unconfirmed, sample] }

it('keeps confirmed issues across a reload, and drops the sample and unconfirmed ones', () => {
  const s = memory()
  save(s, store)
  expect(load(s).issues.map((i) => i.id)).toEqual(['a'])
})

it('starts over from a record it cannot read', () => {
  for (const raw of ['{not json', JSON.stringify({ ...store, version: 2 }), JSON.stringify({ version: 1, issues: 'x', home: null })])
    expect(load(memory({ [KEY]: raw }))).toEqual(emptyStore)
  expect(load(memory())).toEqual(emptyStore)
  expect(load(null)).toEqual(emptyStore)
})

it('keeps working when the browser refuses to save', () => {
  const full = { setItem: () => {
    throw new DOMException('full', 'QuotaExceededError')
  } }
  expect(() => save(full, store)).not.toThrow()
})

it('marks an issue fixed and reopens it', () => {
  const fixed = reducer(store, { type: 'mark_fixed', issueId: 'a', at: '2027-01-02T12:00:00Z' })
  expect(fixed.issues[0]).toMatchObject({ status: 'fixed', fixed_at: '2027-01-02T12:00:00Z' })
  expect(reducer(fixed, { type: 'reopen', issueId: 'a' }).issues[0]).toMatchObject({ status: 'open', fixed_at: null })
})

describe('mergeSaved', () => {
  const at = (id: string, created: string, thread = 0, fields: Partial<Issue> = {}) =>
    newIssue({ id, note: 'x', problem_type: 'mold', answers: { confirm_mold: true }, created_at: created, thread: Array(thread).fill(item('agent', 'text')), ...fields })

  it("keeps the issues from both tabs, so one tab doesn't erase what the other added", () => {
    const mine: Store = { version: 1, home: null, issues: [at('b', '2026-12-16T10:00:00Z')] }
    const theirs: Store = { version: 1, home: null, issues: [at('a', '2026-12-15T10:00:00Z')] }
    expect(mergeSaved(mine, theirs).issues.map((i) => i.id)).toEqual(['a', 'b'])
  })

  it('takes the issue further along, and at the same length the one saved last', () => {
    const mine: Store = { version: 1, home: null, issues: [at('a', '2026-12-16T10:00:00Z', 3), at('b', '2026-12-16T11:00:00Z', 2)] }
    const theirs: Store = {
      version: 1,
      home: null,
      issues: [at('a', '2026-12-16T10:00:00Z', 2), at('b', '2026-12-16T11:00:00Z', 2, { status: 'fixed', fixed_at: '2026-12-16T12:00:00Z' })],
    }
    const merged = mergeSaved(mine, theirs).issues
    expect(merged[0].thread).toHaveLength(3)
    expect(merged[1].status).toBe('fixed')
  })

  it("takes the other tab's home unless it has none", () => {
    const home = { address: '39-06 114th Street, Queens', apartment: '4B', bbl: '1', building: {} } as Home
    expect(mergeSaved({ ...emptyStore, home }, emptyStore).home).toBe(home)
    expect(mergeSaved(emptyStore, { ...emptyStore, home }).home).toBe(home)
  })

  it('settles: two tabs that merged each other save the same text, so they stop', () => {
    const a: Store = { version: 1, home: null, issues: [at('a', '2026-12-15T10:00:00Z', 1)] }
    const b: Store = { version: 1, home: null, issues: [at('b', '2026-12-16T10:00:00Z', 1)] }
    const aAfter = mergeSaved(a, parseSaved(JSON.stringify(toSaved(b)))!)
    const bAfter = mergeSaved(b, parseSaved(JSON.stringify(toSaved(aAfter)))!)
    expect(JSON.stringify(toSaved(bAfter))).toBe(JSON.stringify(toSaved(aAfter)))
  })
})
