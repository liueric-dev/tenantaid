import { expect, it } from 'vitest'
import type { Analysis, Finding } from './api'
import { findingFor, looksLikeQuestion, reportOf, settleSeveral, splitFindings } from './report'

const finding = (problem_type: string) => ({ problem_type }) as Finding
const analysis = (...types: string[]) => ({ findings: types.map(finding), photo: null }) as unknown as Analysis

it('makes one issue per problem, each holding only its own finding', () => {
  const parts = splitFindings(analysis('mold', 'leak', 'mold'))
  expect(parts.map((p) => p.type)).toEqual(['mold', 'leak'])
  expect(parts[1].analysis.findings).toEqual([finding('leak')])
  expect(parts[1].analysis.photo).toBeNull()
})

it('reads back an issue’s problem from a follow-up', () => {
  expect(findingFor(analysis('mold', 'leak'), 'leak')?.problem_type).toBe('leak')
  expect(findingFor(analysis('mold'), 'leak')).toBeNull()
})

it('sends a question to the chat and a description to the check', () => {
  expect(looksLikeQuestion('Can my landlord retaliate if I complain? ')).toBe(true)
  expect(looksLikeQuestion("My hot water isn't hot")).toBe(false)
})

it('opens an issue for each problem the tenant confirmed on a several-problem card', () => {
  const outcome = (o: string) => (f: Finding) => ({ ...f, outcome: o }) as Finding
  const decided = (...types: string[]) => ({ ...analysis(...types), findings: analysis(...types).findings.map(outcome('violation')) }) as Analysis
  const asking = (...types: string[]) => ({ ...analysis(...types), findings: analysis(...types).findings.map(outcome('needs_answer')) }) as Analysis

  expect(settleSeveral(analysis(), true)).toEqual({ kind: 'none' })
  expect(settleSeveral(decided('leak'), true)).toMatchObject({ kind: 'one', part: { type: 'leak' } })
  // A decided problem needs the building first; the address is asked once, here, before the issues split.
  expect(settleSeveral(decided('mold', 'leak'), true)).toEqual({ kind: 'address' })
  expect(settleSeveral({ ...decided('mold', 'leak'), building: {} } as Analysis, true).kind).toBe('split')
  expect(settleSeveral(asking('mold', 'leak'), true).kind).toBe('split')
  const s = settleSeveral(decided('mold', 'leak', 'pests'), false)
  expect(s.kind === 'split' && [s.head.type, s.rest.map((p) => p.type)]).toEqual(['mold', ['leak', 'pests']])
})

it('follows up the report the tenant made: a description, a photo, or a picked problem', () => {
  expect(reportOf({ note: 'my sink leaks', photo_ids: [], problem_type: 'leak' })).toEqual({ note: 'my sink leaks' })
  expect(reportOf({ note: undefined, photo_ids: ['upload-1'], problem_type: 'leak' })).toEqual({ photoId: 'upload-1' })
  expect(reportOf({ note: undefined, photo_ids: [], problem_type: 'leak' })).toEqual({ problemType: 'leak' })
  // a description typed after a photo found nothing is the report now
  expect(reportOf({ note: 'mice in the kitchen', photo_ids: ['upload-1'], problem_type: null })).toEqual({ note: 'mice in the kitchen' })
})
