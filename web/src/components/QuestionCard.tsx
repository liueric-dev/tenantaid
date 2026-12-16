import { useState } from 'react'
import type { Answers, PossibleOutcome, Question } from '../api'
import { asPicked, encodeAnswers, foldedConfirms, shownFacts, viewOf, withConfirms, type Choice } from '../answers'
import { shortDeadline } from '../deadline'
import { Spinner } from './ui'

type Props = {
  questions: Question[]
  possible?: PossibleOutcome[]
  retake?: string | null
  known?: Record<string, unknown> // facts read from the tenant's description
  answered?: Answers | null // once sent, the card stays in the thread showing what was picked
  sending?: boolean
  onSubmit: (answers: Answers) => void
}

const choiceClass = (on: boolean) =>
  `min-h-11 rounded-lg px-3.5 text-sm ${
    on ? 'border-2 border-stamp bg-stamp-tint font-bold text-stamp-dark' : 'border border-control bg-sheet text-ink hover:border-ink'
  } disabled:cursor-default`

// Component 6, shown as the needs_answer notice: confirm the problem and give the facts the rule needs.
// One submit sends every answer with the same report, so the API decides in one step.
export function QuestionCard({ questions, possible = [], retake, known = {}, answered, sending = false, onSubmit }: Props) {
  const [picked, setPicked] = useState<Record<string, Choice['value'] | undefined>>({})
  const [typed, setTyped] = useState<Record<string, { text: string; unit: 'F' | 'C' }>>({})
  const done = Boolean(answered)
  const facts = questions.map((q) => q.fact)
  const folded = foldedConfirms(facts)
  const current: Record<string, unknown> = done ? asPicked(answered ?? {}, folded) : picked
  const shown = shownFacts(facts, current)
  for (const confirm of Object.keys(folded)) shown.delete(confirm) // asked by the choice that stands in for it
  // Only what is on screen is sent: a reading typed before the tenant switched to "heat" stays behind.
  const onScreen = Object.fromEntries(Object.entries(encodeAnswers(picked, typed)).filter(([fact]) => shown.has(fact)))
  const answers = withConfirms(onScreen, folded)
  const standIns = new Set(Object.values(folded))
  const views = questions.filter((q) => shown.has(q.fact)).map((q) => viewOf(q, standIns.has(q.fact), known))
  const confirming = questions.some((q) => q.fact.startsWith('confirm_'))

  return (
    <article className="flex flex-col gap-4 rounded-xl border-2 border-dashed border-control bg-sheet p-4">
      <div>
        <h2 className="text-[17px] font-bold">{confirming ? "Confirm what's happening" : 'A few more facts'}</h2>
        {!done && <p className="mt-1 text-sm text-ink-soft">A few quick questions before I check the law.</p>}
      </div>
      {views.map((v) => {
        const labelId = `q-${v.fact}`
        return (
          <fieldset key={v.fact} className="flex flex-col gap-2" disabled={done || sending}>
            <legend id={labelId} className="mb-2 text-sm">
              {v.label}
            </legend>
            {v.kind === 'choice' ? (
              <div className={`gap-2 ${v.choices.length === 4 ? 'grid grid-cols-2' : 'flex flex-wrap'}`}>
                {v.choices.map((c) => {
                  const on = current[v.fact] === c.value
                  return (
                    <button
                      key={c.label}
                      type="button"
                      aria-pressed={on}
                      onClick={() => setPicked({ ...picked, [v.fact]: c.value })}
                      className={choiceClass(on)}
                    >
                      {c.label}
                    </button>
                  )
                })}
              </div>
            ) : (
              <div className="flex items-center gap-2">
                <input
                  inputMode="decimal"
                  aria-labelledby={labelId}
                  value={done ? String(answered?.[v.fact] ?? '') : (typed[v.fact]?.text ?? '')}
                  onChange={(e) => setTyped({ ...typed, [v.fact]: { text: e.target.value, unit: typed[v.fact]?.unit ?? 'F' } })}
                  className="min-h-11 w-[88px] rounded-lg border-2 border-stamp bg-sheet px-3 text-[17px] font-bold"
                />
                {v.kind === 'temperature' && (
                  <div role="group" aria-label="Unit" className="flex overflow-hidden rounded-lg border border-control">
                    {(['F', 'C'] as const).map((u) => {
                      const on = done ? u === 'F' : (typed[v.fact]?.unit ?? 'F') === u
                      return (
                        <button
                          key={u}
                          type="button"
                          aria-pressed={on}
                          onClick={() => setTyped({ ...typed, [v.fact]: { text: typed[v.fact]?.text ?? '', unit: u } })}
                          className={`min-h-[42px] min-w-11 text-sm ${u === 'C' ? 'border-l border-control' : ''} ${
                            on ? 'bg-stamp-tint font-bold text-stamp-dark' : 'bg-sheet'
                          }`}
                        >
                          °{u}
                        </button>
                      )
                    })}
                  </div>
                )}
              </div>
            )}
            {v.help && !done && <p className="rounded-lg bg-paper px-3 py-2.5 text-[13px] leading-[1.45] text-ink-soft">{v.help}</p>}
          </fieldset>
        )
      })}
      {retake && !done && <p className="text-[13px] text-ink-muted">{retake}</p>}
      {!done && possible.length > 0 && <CouldBe possible={possible} />}
      {!done && (
        <button
          type="button"
          disabled={sending || Object.keys(answers).length === 0}
          onClick={() => onSubmit(answers)}
          className="flex min-h-12 items-center justify-center gap-2 rounded-[10px] bg-stamp text-[15px] font-bold text-sheet hover:bg-stamp-dark disabled:opacity-50"
        >
          {sending && <Spinner />}
          Check what the law says
        </button>
      )}
    </article>
  )
}

// "It could be: class A (90 days), B (30 days) or not a violation", from possible_outcomes.
function CouldBe({ possible }: { possible: PossibleOutcome[] }) {
  const parts: string[] = []
  for (const o of possible) {
    let p: string | null = null
    if (o.class) p = `class ${o.class}${shortDeadline(o.deadline_text) ? ` (${shortDeadline(o.deadline_text)})` : ''}`
    else if (o.class_options) p = "a class HPD's inspector picks"
    else if (o.deadline_text === 'n/a') p = 'not a violation'
    else if (o.deadline_text === 'unsettled') p = "something the law doesn't settle"
    if (p && !parts.includes(p)) parts.push(p)
  }
  if (!parts.length) return null
  const text = parts.length === 1 ? parts[0] : `${parts.slice(0, -1).join(', ')} or ${parts[parts.length - 1]}`
  return (
    <p className="border-t border-[#e3e9e5] pt-3 text-[13px] leading-relaxed text-ink-soft">
      <span className="font-bold">It could be:</span> {text}
    </p>
  )
}
