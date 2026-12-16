import { describe, expect, it } from 'vitest'
import { answerLabel, asPicked, cardAnswers, encodeAnswers, foldedConfirms, NEITHER, shownFacts, toFahrenheit, viewOf, withConfirms } from './answers'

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

describe('the heat or hot water choice stands in for the confirmation', () => {
  const facts = ['confirm_heat-hot-water', 'hhw_problem', 'water_temp_f']
  const folded = foldedConfirms(facts)

  it('only when both are on the card', () => {
    expect(folded).toEqual({ 'confirm_heat-hot-water': 'hhw_problem' })
    expect(foldedConfirms(['confirm_heat-hot-water', 'water_temp_f'])).toEqual({})
  })
  it('sends a yes with the choice, and a no for "Neither"', () => {
    expect(withConfirms({ hhw_problem: 'hot_water', water_temp_f: 104 }, folded)).toEqual({
      hhw_problem: 'hot_water',
      water_temp_f: 104,
      'confirm_heat-hot-water': true,
    })
    expect(withConfirms({ hhw_problem: NEITHER }, folded)).toEqual({ 'confirm_heat-hot-water': false })
    expect(withConfirms({}, folded)).toEqual({}) // nothing picked: nothing confirmed
  })
  it('offers "Neither" only when standing in', () => {
    const q = { fact: 'hhw_problem', question: '?', type: 'enum', options: ['heat', 'hot_water'] }
    const labels = (v: ReturnType<typeof viewOf>) => (v.kind === 'choice' ? v.choices.map((c) => c.label) : [])
    expect(labels(viewOf(q, true))).toContain('Neither')
    expect(labels(viewOf(q))).not.toContain('Neither')
  })
  it('shows a sent "no" as "Neither"', () => {
    expect(asPicked({ 'confirm_heat-hot-water': false }, folded)).toMatchObject({ hhw_problem: NEITHER })
  })
})

describe('a confirmation the description already answered part of', () => {
  const q = { fact: 'confirm_heat-hot-water', question: 'Is your apartment too cold, or is your tap water not hot enough?', type: 'bool', options: null }
  it('names what the tenant wrote about', () => {
    expect(viewOf(q, false, { hhw_problem: 'hot_water' }).label).toBe('Is it the hot water?')
    expect(viewOf(q, false, { hhw_problem: 'heat' }).label).toBe('Is it the heat?')
  })
  it('asks about both when it named neither', () => {
    expect(viewOf(q).label).toBe('Is it about the heat or the hot water?')
  })
})

describe('the window problem on the card', () => {
  const facts = ['confirm_window', 'window_problem', 'window_fire_escape_access', 'child_10_or_under']
  const folded = foldedConfirms(facts)
  const shown = (picked: Record<string, unknown>) => [...shownFacts(facts, picked)]

  it('stands in for the confirmation, with "Neither" for a no', () => {
    expect(folded).toEqual({ confirm_window: 'window_problem' })
    expect(withConfirms({ window_problem: 'bars', window_fire_escape_access: true }, folded)).toEqual({
      window_problem: 'bars',
      window_fire_escape_access: true,
      confirm_window: true,
    })
    expect(withConfirms({ window_problem: NEITHER }, folded)).toEqual({ confirm_window: false })
  })
  it('asks about a child only for a guard, and the fire escape for a guard or bars', () => {
    expect(shown({})).toEqual(['confirm_window', 'window_problem'])
    expect(shown({ window_problem: 'guard' })).toEqual(facts)
    expect(shown({ window_problem: 'bars' })).toEqual(['confirm_window', 'window_problem', 'window_fire_escape_access'])
    expect(shown({ window_problem: 'glass_or_lock' })).toEqual(['confirm_window', 'window_problem'])
    expect(shown({ window_problem: NEITHER })).toEqual(['confirm_window', 'window_problem'])
    expect([...shownFacts(['written_request'], {})]).toEqual(['written_request']) // the choice was made on an earlier card
  })
  it('words the confirmation by the problem the description named', () => {
    const q = { fact: 'confirm_window', question: 'Is this window broken…?', type: 'bool', options: null }
    expect(viewOf(q, false, { window_problem: 'bars' }).label).toBe('Are there bars or a gate on the window?')
    expect(viewOf(q).label).toBe('Is this window broken…?')
  })
})

describe('cardAnswers', () => {
  it('merges each problem on a card, with the confirmations its choices give', () => {
    const mold = ['confirm_mold', 'location', 'mold_area_sqft']
    const heat = ['confirm_heat-hot-water', 'hhw_problem', 'water_temp_f', 'indoor_temp_f']
    const picked = { confirm_mold: true, location: 'dwelling unit', hhw_problem: 'hot_water' }
    // The room reading was typed before the tenant picked the hot water, so it stays behind.
    const typed = { water_temp_f: { text: '104', unit: 'F' as const }, indoor_temp_f: { text: '60', unit: 'F' as const } }
    expect(cardAnswers([mold, heat], picked, typed)).toEqual({
      confirm_mold: true,
      location: 'dwelling unit',
      hhw_problem: 'hot_water',
      'confirm_heat-hot-water': true,
      water_temp_f: 104,
    })
  })
  it('sends a no for a problem the tenant answered with Neither', () => {
    expect(cardAnswers([['confirm_window', 'window_problem']], { window_problem: NEITHER }, {})).toEqual({ confirm_window: false })
  })
})
