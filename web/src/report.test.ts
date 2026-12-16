import { expect, it } from 'vitest'
import type { Analysis, Finding } from './api'
import { findingFor, looksLikeQuestion, splitFindings } from './report'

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
