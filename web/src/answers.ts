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

export function viewOf(q: Question): QuestionView {
  const copy = QUESTION_COPY[q.fact] ?? (q.fact.startsWith('confirm_') ? QUESTION_COPY[q.fact.replace('confirm_', 'confirm:')] : undefined)
  const label = copy?.label ?? q.question
  const help = copy?.help
  if (copy?.choices) return { fact: q.fact, label, help, kind: 'choice', choices: copy.choices }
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

// A question that only fits one answer to another question on the same card waits for that answer: the hot tap
// reading shows once the tenant says it's the hot water. If the other question isn't on the card, it shows.
const SHOWN_WHEN: Record<string, [string, string]> = {
  water_temp_f: ['hhw_problem', 'hot_water'],
  indoor_temp_f: ['hhw_problem', 'heat'],
}
export function shownFacts(facts: string[], picked: Record<string, unknown>): Set<string> {
  return new Set(
    facts.filter((f) => {
      const when = SHOWN_WHEN[f]
      return !when || !facts.includes(when[0]) || picked[when[0]] === when[1]
    }),
  )
}

// An answer as the tenant picked it: a mold size of 15 reads "10 to under 30 sq ft", the range they chose.
export function answerLabel(fact: string, value: unknown): string | null {
  return QUESTION_COPY[fact]?.choices?.find((c) => c.value === value && c.value !== null)?.label ?? null
}
