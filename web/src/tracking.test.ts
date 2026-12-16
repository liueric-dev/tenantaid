import { expect, it } from 'vitest'
import type { Analysis, Finding } from './api'
import { rowStatus } from './issues'
import { newIssue } from './state/reducer'
import type { Issue } from './state/types'
import { actions, daysSince, timeline } from './tracking'

const TODAY = new Date(2026, 11, 21, 15) // Dec 21, the boards' "today"
const STEPS = ['A1', 'A2', 'A4', 'A6'].map((code) => ({ code, title: code }))

function hotWater(fields: Partial<Issue> = {}, f: Partial<Finding> = {}): Issue {
  const finding = { problem_type: 'heat-hot-water', title: 'Heat and hot water', outcome: 'violation', class: 'C', next_steps: STEPS, facts_used: [], citations: [], questions: [], ...f }
  return newIssue({ id: 'i1', problem_type: 'heat-hot-water', analysis: { findings: [finding] } as unknown as Analysis, ...fields })
}

const sent = { text: 'Dear…', sent: { date: '2026-12-16', method: 'Certified mail' } }
const filed = { text: 'Heat and hot water…', number: '', filed_at: '2026-12-16' }

it('offers the letter for every repair, and 311 by the finding\'s steps, only for an outcome the API drafts a letter for', () => {
  expect(actions(hotWater())).toEqual({ letter: true, report311: true })
  // a row without step A1 (all the pests rows) still gets the letter: tell the landlord first, for any repair (Task 020)
  expect(actions(hotWater({}, { outcome: 'not_settled', next_steps: [{ code: 'A2', title: '' }] }))).toEqual({ letter: true, report311: true })
  expect(actions(hotWater({}, { next_steps: [] }))).toEqual({ letter: true, report311: false })
  for (const outcome of ['no_violation', 'not_landlord_responsibility', 'needs_answer'] as const)
    expect(actions(hotWater({}, { outcome }))).toEqual({ letter: false, report311: false })
})

it('counts whole local days from the date the tenant entered', () => {
  expect(daysSince('2026-12-16', TODAY)).toBe(5)
  expect(daysSince('2026-12-21', TODAY)).toBe(0)
  expect(daysSince('2026-12-25', TODAY)).toBe(0)
})

it('puts "Now" on the letter first, then 311, then waiting for HPD once 311 has it', () => {
  const state = (i: Issue) => timeline(i, TODAY).map((s) => `${s.key}:${s.state}`)
  expect(state(hotWater({ letter: { text: 'Dear…', sent: false } }))).toEqual(['letter:now', '311:todo', 'waiting:todo', 'court:todo'])
  expect(state(hotWater({ letter: sent }))).toEqual(['letter:done', '311:now', 'waiting:todo', 'court:todo'])
  expect(state(hotWater({ letter: sent, complaint_311: filed }))).toEqual(['letter:done', '311:done', 'waiting:now', 'court:todo'])
  // 311 before the letter: HPD is still what the tenant is waiting on
  expect(state(hotWater({ complaint_311: filed }))).toEqual(['letter:todo', '311:done', 'waiting:now', 'court:todo'])
})

it('says what was recorded on each step, and asks for the 311 number until it is there', () => {
  const steps = timeline(hotWater({ letter: sent, complaint_311: filed }), TODAY)
  expect(steps.map((s) => s.detail)).toEqual([
    'Dec 16, certified mail',
    'Dec 16 · Add your 311 number',
    '5 days since your 311 complaint',
    'An HP action asks a judge to order the repair.',
  ])
  expect(steps[1].addNumber).toBe(true)
  const numbered = timeline(hotWater({ complaint_311: { ...filed, number: '311-12345678' } }), TODAY)
  expect(numbered[1]).toMatchObject({ detail: 'Dec 16 · 311-12345678', addNumber: false })
})

it('shows the letter, and 311 and court only when the finding has them', () => {
  const noA1 = hotWater({ complaint_311: filed }, { next_steps: [{ code: 'A2', title: '' }] })
  expect(timeline(noA1, TODAY).map((s) => s.key)).toEqual(['letter', '311', 'waiting'])
  expect(timeline(hotWater({}, { next_steps: [] }), TODAY).map((s) => s.key)).toEqual(['letter'])
})

it('points a row without step A1 at the letter first', () => {
  expect(rowStatus(hotWater({}, { next_steps: [{ code: 'A2', title: '' }] }), TODAY).next?.text).toBe('Next: draft the letter')
  expect(rowStatus(hotWater({}, { outcome: 'no_violation' }), TODAY).next).toBeUndefined()
})

it('gives the row the tracking line once something is recorded', () => {
  expect(rowStatus(hotWater({ letter: sent, complaint_311: filed }), TODAY)).toEqual({
    line: '5 days since your 311 complaint',
    next: { text: 'Next: waiting for HPD to inspect', tone: 'waiting' },
  })
  expect(rowStatus(hotWater({ letter: sent }), TODAY)).toEqual({ line: 'Letter sent Dec 16', next: { text: 'Next: report it to 311', tone: 'action' } })
  // a letter drafted but not sent changes nothing yet
  expect(rowStatus(hotWater({ letter: { text: 'Dear…', sent: false } }), TODAY).next?.text).toBe('Next: draft the letter')
})
