// How the tenant's taps and typing become the API's answers.
import type { Answers, Question } from './api'
import { ENUM_LABELS } from './api'
import { QUESTION_COPY } from './copy'

export type Choice = { label: string; value: boolean | number | string | null } // null: "Not sure", sends nothing

export type QuestionView =
  | { fact: string; label: string; help?: string; kind: 'choice'; choices: Choice[] }
  | { fact: string; label: string; help?: string; kind: 'temperature' }
  | { fact: string; label: string; help?: string; kind: 'number' }

export const isTemperature = (fact: string) => fact.endsWith('_temp_f')

// `confirming`: the question also stands in for the problem's confirmation, so it offers "Neither" (see FOLDED).
// `known`: facts read from the tenant's description, which can word the question (QuestionCopy.labelBy).
export function viewOf(q: Question, confirming = false, known: Record<string, unknown> = {}): QuestionView {
  const copy = QUESTION_COPY[q.fact] ?? (q.fact.startsWith('confirm_') ? QUESTION_COPY[q.fact.replace('confirm_', 'confirm:')] : undefined)
  const by = copy?.labelBy
  const label = (by && by.labels[String(known[by.fact])]) ?? copy?.label ?? q.question
  const help = copy?.help
  if (copy?.choices)
    return { fact: q.fact, label, help, kind: 'choice', choices: confirming ? [...copy.choices, { label: 'Neither', value: NEITHER }] : copy.choices }
  if (q.type === 'bool')
    return { fact: q.fact, label, help, kind: 'choice', choices: [{ label: 'Yes', value: true }, { label: 'No', value: false }] }
  if (q.type === 'enum' && q.options)
    return { fact: q.fact, label, help, kind: 'choice', choices: q.options.map((o) => ({ label: ENUM_LABELS[o] ?? humanize(o), value: o })) }
  if (isTemperature(q.fact)) return { fact: q.fact, label, help, kind: 'temperature' }
  return { fact: q.fact, label, help, kind: 'number' }
}

const humanize = (s: string) => s.charAt(0).toUpperCase() + s.slice(1).replace(/_/g, ' ')

// A reading typed in °C is sent in °F, to one decimal.
export function toFahrenheit(value: number, unit: 'F' | 'C'): number {
  return unit === 'F' ? value : Math.round((value * 9) / 5 * 10 + 320) / 10
}

// What the card holds, to what is sent. Empty or "Not sure" answers are left out, so the question stays open.
export function encodeAnswers(
  picked: Record<string, Choice['value'] | undefined>,
  typed: Record<string, { text: string; unit: 'F' | 'C' }>,
): Answers {
  const out: Answers = {}
  for (const [fact, v] of Object.entries(picked)) if (v !== undefined && v !== null) out[fact] = v
  for (const [fact, t] of Object.entries(typed)) {
    const n = Number(t.text.trim().replace(',', '.'))
    if (t.text.trim() && Number.isFinite(n)) out[fact] = isTemperature(fact) ? toFahrenheit(n, t.unit) : n
  }
  return out
}

// A question that only fits some answers to another question on the same card waits for one of them: the hot tap
// reading shows once the tenant says it's the hot water, and the child question once they say it's a window guard.
// If the other question isn't on the card, it shows.
const SHOWN_WHEN: Record<string, [string, unknown[]]> = {
  water_temp_f: ['hhw_problem', ['hot_water']],
  indoor_temp_f: ['hhw_problem', ['heat']],
  child_10_or_under: ['window_problem', ['guard']],
  written_request: ['window_problem', ['guard']],
  window_fire_escape_access: ['window_problem', ['guard', 'bars']],
}
export function shownFacts(facts: string[], picked: Record<string, unknown>): Set<string> {
  return new Set(
    facts.filter((f) => {
      const when = SHOWN_WHEN[f]
      return !when || !facts.includes(when[0]) || when[1].includes(picked[when[0]])
    }),
  )
}

// An answer as the tenant picked it: a mold size of 15 reads "10 to under 30 sq ft", the range they chose.
export function answerLabel(fact: string, value: unknown): string | null {
  return QUESTION_COPY[fact]?.choices?.find((c) => c.value === value && c.value !== null)?.label ?? null
}

// A confirmation that a choice on the same card already gives. Picking "The hot water isn't hot" says yes to a heat
// or hot water problem, and "Neither" says no, so the Yes/No confirmation isn't shown; its answer goes with the
// choice. The same for the window problem. The tenant still confirms: nothing is sent until they pick.
const FOLDED: Record<string, string> = { 'confirm_heat-hot-water': 'hhw_problem', confirm_window: 'window_problem' }
export const NEITHER = 'neither' // only on the card; never sent

// {confirm fact: the question that stands in for it}, for the pairs that are both on this card.
export function foldedConfirms(facts: string[]): Record<string, string> {
  return Object.fromEntries(Object.entries(FOLDED).filter(([confirm, by]) => facts.includes(confirm) && facts.includes(by)))
}

// What is sent: the choice, with the confirmation it gives.
export function withConfirms(answers: Answers, folded: Record<string, string>): Answers {
  const out = { ...answers }
  for (const [confirm, by] of Object.entries(folded)) {
    if (out[by] === NEITHER) {
      delete out[by]
      out[confirm] = false
    } else if (out[by] !== undefined) out[confirm] = true
  }
  return out
}

// The other way, to show a sent card as the tenant left it: a "no" to the confirmation was "Neither".
export function asPicked(answers: Answers, folded: Record<string, string>): Answers {
  const out = { ...answers }
  for (const [confirm, by] of Object.entries(folded)) if (out[confirm] === false) out[by] = NEITHER
  return out
}

// The facts a card shows: each question that fits the answers so far, less the confirmations a choice stands in for.
export function visibleFacts(facts: string[], picked: Record<string, unknown>): Set<string> {
  const shown = shownFacts(facts, picked)
  for (const confirm of Object.keys(foldedConfirms(facts))) shown.delete(confirm)
  return shown
}

// What one card sends. Each problem on it (one, or several from one description) gives the answers on screen, with
// the confirmations its choices stand for; a reading typed before the tenant switched to "heat" stays behind.
export function cardAnswers(
  groups: string[][],
  picked: Record<string, Choice['value'] | undefined>,
  typed: Record<string, { text: string; unit: 'F' | 'C' }>,
): Answers {
  const encoded = encodeAnswers(picked, typed)
  const out: Answers = {}
  for (const facts of groups) {
    const shown = visibleFacts(facts, picked)
    const onScreen = Object.fromEntries(Object.entries(encoded).filter(([fact]) => shown.has(fact)))
    Object.assign(out, withConfirms(onScreen, foldedConfirms(facts)))
  }
  return out
}
