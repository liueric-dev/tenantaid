import { describe, expect, it } from 'vitest'
import { answerLabel, encodeAnswers, shownFacts, toFahrenheit, viewOf } from './answers'

describe('encodeAnswers', () => {
  it('leaves out "Not sure" and empty answers, so the question stays open', () => {
    expect(encodeAnswers({ confirm_mold: true, location: null, mold_area_sqft: undefined }, { water_temp_f: { text: ' ', unit: 'F' } })).toEqual({
      confirm_mold: true,
    })
  })
  it('sends a °C reading in °F', () => {
    expect(encodeAnswers({}, { water_temp_f: { text: '40', unit: 'C' } })).toEqual({ water_temp_f: 104 })
    expect(encodeAnswers({}, { indoor_temp_f: { text: '18,5', unit: 'C' } })).toEqual({ indoor_temp_f: 65.3 })
  })
  it('ignores text that is not a number', () => {
    expect(encodeAnswers({}, { water_temp_f: { text: 'warm', unit: 'F' } })).toEqual({})
  })
})

it('toFahrenheit', () => {
  expect(toFahrenheit(104, 'F')).toBe(104)
  expect(toFahrenheit(0, 'C')).toBe(32)
  expect(toFahrenheit(48.9, 'C')).toBe(120)
})

describe('viewOf', () => {
  it('asks the mold size as bins, with a "Not sure" that sends nothing', () => {
    const v = viewOf({ fact: 'mold_area_sqft', question: 'How big?', type: 'number', options: null })
    expect(v.kind).toBe('choice')
    if (v.kind !== 'choice') return
    expect(v.choices.map((c) => c.value)).toEqual([5, 15, 35, null])
  })
  it('falls back to the API question with Yes and No', () => {
    const v = viewOf({ fact: 'anti_scald_valve', question: 'Is there an anti-scald valve?', type: 'bool', options: null })
    expect(v).toMatchObject({ label: 'Is there an anti-scald valve?', kind: 'choice', choices: [{ value: true }, { value: false }] })
  })
  it('gives a temperature a unit toggle', () => {
    expect(viewOf({ fact: 'water_temp_f', question: '?', type: 'number', options: null }).kind).toBe('temperature')
  })
})

it('shows a reading only once the tenant says which problem it is', () => {
  const facts = ['hhw_problem', 'water_temp_f', 'indoor_temp_f']
  expect([...shownFacts(facts, {})]).toEqual(['hhw_problem'])
  expect([...shownFacts(facts, { hhw_problem: 'hot_water' })]).toEqual(['hhw_problem', 'water_temp_f'])
  expect([...shownFacts(['water_temp_f'], {})]).toEqual(['water_temp_f'])
})

it('shows a picked size as the range the tenant chose', () => {
  expect(answerLabel('mold_area_sqft', 15)).toBe('10 to under 30 sq ft')
  expect(answerLabel('mold_area_sqft', 12)).toBeNull()
  expect(answerLabel('location', 'common area')).toBe('A hallway or shared area')
})
