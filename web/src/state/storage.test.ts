import { expect, it } from 'vitest'
import type { Analysis } from '../api'
import { emptyStore, newIssue, reducer } from './reducer'
import { KEY, load, save } from './storage'
import type { Store } from './types'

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
