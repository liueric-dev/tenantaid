import { expect, it } from 'vitest'
import type { Analysis, Finding } from './api'
import { isConfirmed, isListed, rowStatus, sortIssues } from './issues'
import { item, newIssue } from './state/reducer'
import type { Issue } from './state/types'

const NOON = '2026-12-16T12:00:00Z'

function finding(fields: Partial<Finding>): Finding {
  return {
    problem_type: 'mold',
    title: 'Mold',
    outcome: 'violation',
    class: 'B',
    deadline: { value: 30, unit: 'days', text: '30 days from mailing of notice' },
    next_steps: [{ code: 'A1', title: 'Tell your landlord in writing' }],
    facts_used: [],
    citations: [],
    questions: [],
    ...fields,
  } as Finding
}

function issue(f: Partial<Finding> | null, fields: Partial<Issue> = {}): Issue {
  const type = f?.problem_type ?? 'mold'
  return newIssue({
    id: crypto.randomUUID(),
    note: 'There is mold in my bathroom',
    problem_type: type,
    created_at: NOON,
    analysis: f ? ({ findings: [finding({ problem_type: type, ...f })] } as unknown as Analysis) : null,
    ...fields,
  })
}

it('lists an issue only once the tenant has said yes to its problem', () => {
  const asked = issue({ outcome: 'needs_answer', class: null })
  expect(isConfirmed(asked)).toBe(false)
  expect(isConfirmed({ ...asked, answers: { confirm_mold: true } })).toBe(true)
  expect(isConfirmed(issue({ outcome: 'violation' }))).toBe(true)
  expect(isConfirmed(issue(null, { note: undefined }))).toBe(true) // a picked problem
  // A photo report waits for the yes, like a description (Task 016).
  const photo = issue({ outcome: 'needs_answer', class: null }, { note: undefined, photo_ids: ['upload-abc'] })
  expect(isConfirmed(photo)).toBe(false)
  expect(isConfirmed({ ...photo, answers: { confirm_mold: true } })).toBe(true)
  expect(isConfirmed(issue(null, { problem_type: null }))).toBe(false) // nothing found
  // An analysis about another problem doesn't confirm this one.
  expect(isConfirmed(issue({ problem_type: 'leak' }, { problem_type: 'mold' }))).toBe(false)
  expect(isListed(issue({ outcome: 'violation' }, { sample: true }))).toBe(false)
})

it('sorts by class, C first, then by date, oldest first', () => {
  const older = issue({ class: 'B' }, { title: 'older B', created_at: '2026-12-01T12:00:00Z' })
  const newer = issue({ class: 'B' }, { title: 'newer B' })
  const c = issue({ class: 'C' }, { title: 'C' })
  const a = issue({ class: 'A' }, { title: 'A' })
  const inspector = issue({ outcome: 'inspector_decides', class: null }, { title: 'inspector' })
  const asking = issue({ outcome: 'needs_answer', class: null }, { title: 'asking' })
  const none = issue({ outcome: 'no_violation', class: null }, { title: 'none' })
  expect(sortIssues([none, asking, a, newer, inspector, c, older]).map((i) => i.title)).toEqual([
    'C',
    'older B',
    'newer B',
    'A',
    'inspector',
    'asking',
    'none',
  ])
})

it('says what a violation needs next, in the glossary words', () => {
  expect(rowStatus(issue({}))).toEqual({
    line: '30 days from when HPD mails the violation notice',
    next: { text: 'Next: draft the letter', tone: 'action' },
  })
  // the letter comes first for every repair, even on a row without step A1 (Task 020)
  const noA1 = issue({ next_steps: [{ code: 'A2', title: 'File a 311 complaint so HPD inspects' }] })
  expect(rowStatus(noA1).next?.text).toBe('Next: draft the letter')
  expect(rowStatus(issue({ outcome: 'inspector_decides', class: null })).line).toBe("HPD's inspector picks the class")
})

it('has no next step for an outcome with nothing to fix', () => {
  expect(rowStatus(issue({ outcome: 'no_violation', class: null }))).toEqual({ line: 'Not a violation right now' })
  expect(rowStatus(issue({ outcome: 'not_landlord_responsibility', class: null }))).toEqual({ line: 'Usually yours to fix' })
})

it('asks for what is still open: answers, then the address', () => {
  const asking = issue({ outcome: 'needs_answer', class: null })
  expect(rowStatus(asking)).toEqual({ line: 'Started Dec 16', next: { text: 'Next: answer a few more questions', tone: 'action' } })
  const address = issue({}, { thread: [item('agent', 'address')] })
  expect(rowStatus(address).next?.text).toBe('Next: add your address')
  const given = issue({}, { thread: [item('agent', 'address', { done: true })] })
  expect(rowStatus(given).next?.text).toBe('Next: draft the letter')
})

it('says when a fixed issue was fixed and what class it was', () => {
  expect(rowStatus(issue({ class: 'C' }, { status: 'fixed', fixed_at: '2027-01-02T12:00:00Z' }))).toEqual({
    line: 'Fixed Jan 2 · was class C',
  })
  expect(rowStatus(issue({ outcome: 'no_violation', class: null }, { status: 'fixed', fixed_at: NOON })).line).toBe('Fixed Dec 16')
})
