import { useState } from 'react'
import type { Answers, PossibleOutcome, Question } from '../api'
import { asPicked, cardAnswers, foldedConfirms, viewOf, visibleFacts, type Choice, type QuestionView } from '../answers'
import { PROBLEM_TITLES } from '../copy'
import { shortDeadline } from '../deadline'
import { Spinner } from './ui'

// One problem's questions. A card holds one, or several when one description names several problems
// (SeveralProblems.dc.html); then each gets a "1 of 2 · Mold" heading and one submit checks them all.
export type QuestionGroup = {
  type: string
  questions: Question[]
  possible?: PossibleOutcome[]
  known?: Record<string, unknown> // facts read from the tenant's description
}

type Props = {
  groups: QuestionGroup[]
  retake?: string | null
  answered?: Answers | null // once sent, the card stays in the thread showing what was picked
  sending?: boolean
  onSubmit: (answers: Answers) => void
}

// A choice keeps its size when picked: the border stays 1px, with an inset shadow for the second pixel of the
// mockup's 2px border, and the label reserves the width of its bold form (ChoiceLabel). In the two-column grid the
// side padding is 12px, so "10 to under 30 sq ft" fits on one line at 390px.
const choiceClass = (on: boolean, inGrid: boolean) =>
  `min-h-11 rounded-lg border ${inGrid ? 'px-3' : 'px-3.5'} text-sm ${
    on
      ? 'border-stamp bg-stamp-tint font-bold text-stamp-dark shadow-[inset_0_0_0_1px_var(--color-stamp)]'
      : 'border-control bg-sheet text-ink hover:border-ink'
  } disabled:cursor-default`

// The label over a hidden bold copy of itself, so turning bold doesn't widen the button or wrap the text.
function ChoiceLabel({ text }: { text: string }) {
  return (
    <span className="grid">
      <span aria-hidden className="invisible col-start-1 row-start-1 font-bold">
        {text}
      </span>
      <span className="col-start-1 row-start-1">{text}</span>
    </span>
  )
}

// Component 6, shown as the needs_answer notice: confirm the problem and give the facts the rule needs.
// One submit sends every answer with the same report, so the API decides in one step.
export function QuestionCard({ groups, retake, answered, sending = false, onSubmit }: Props) {
  const [picked, setPicked] = useState<Record<string, Choice['value'] | undefined>>({})
  const [typed, setTyped] = useState<Record<string, { text: string; unit: 'F' | 'C' }>>({})
  const done = Boolean(answered)
  const several = groups.length > 1
  const answers = cardAnswers(
    groups.map((g) => g.questions.map((q) => q.fact)),
    picked,
    typed,
  )
  const confirming = groups.some((g) => g.questions.some((q) => q.fact.startsWith('confirm_')))
  const submit = several ? (groups.length === 2 ? 'Check both' : `Check all ${groups.length}`) : 'Check what the law says'

  return (
    <article className="flex flex-col gap-4 rounded-xl border-2 border-dashed border-control bg-sheet p-4">
      {!several && <h2 className="text-[17px] font-bold">{confirming ? "Confirm what's happening" : 'A few more facts'}</h2>}
      {groups.map((g, n) => {
        const facts = g.questions.map((q) => q.fact)
        const folded = foldedConfirms(facts)
        const current: Record<string, unknown> = done ? asPicked(answered ?? {}, folded) : picked
        const shown = visibleFacts(facts, current)
        const standIns = new Set(Object.values(folded))
        const views = g.questions.filter((q) => shown.has(q.fact)).map((q) => viewOf(q, standIns.has(q.fact), g.known))
        return (
          <section key={g.type} aria-label={several ? PROBLEM_TITLES[g.type] : undefined} className={`flex flex-col gap-4 ${n > 0 ? 'border-t border-[#e3e9e5] pt-4' : ''}`}>
            {several && (
              <h2 className="flex items-baseline gap-2.5">
                <span className="text-[13px] font-extrabold text-ink-soft">
                  {n + 1} of {groups.length}
                </span>
                <span className="text-[15px] font-bold">{PROBLEM_TITLES[g.type] ?? g.type}</span>
              </h2>
            )}
            {views.map((v) => (
              <Asked
                key={v.fact}
                view={v}
                current={current}
                disabled={done || sending}
                typed={done ? { text: String(answered?.[v.fact] ?? ''), unit: 'F' } : typed[v.fact]}
                onPick={(value) => setPicked({ ...picked, [v.fact]: value })}
                onType={(t) => setTyped({ ...typed, [v.fact]: t })}
                showHelp={!done}
              />
            ))}
            {!done && !several && (g.possible?.length ?? 0) > 0 && <CouldBe possible={g.possible ?? []} />}
          </section>
        )
      })}
      {retake && !done && <p className="text-[13px] text-ink-muted">{retake}</p>}
      {!done && (
        <button
          type="button"
          disabled={sending || Object.keys(answers).length === 0}
          onClick={() => onSubmit(answers)}
          className="flex min-h-12 items-center justify-center gap-2 rounded-[10px] bg-stamp text-[15px] font-bold text-sheet hover:bg-stamp-dark disabled:opacity-50"
        >
          {sending && <Spinner />}
          {submit}
        </button>
      )}
    </article>
  )
}

// One question: choice buttons, or a number with its unit.
function Asked({
  view: v,
  current,
  disabled,
  typed,
  onPick,
  onType,
  showHelp,
}: {
  view: QuestionView
  current: Record<string, unknown>
  disabled: boolean
  typed?: { text: string; unit: 'F' | 'C' }
  onPick: (value: Choice['value']) => void
  onType: (t: { text: string; unit: 'F' | 'C' }) => void
  showHelp: boolean
}) {
  const labelId = `q-${v.fact}`
  const inGrid = v.kind === 'choice' && v.choices.length === 4 // four choices sit in two columns
  const unit = typed?.unit ?? 'F'
  return (
    <fieldset className="flex flex-col gap-2" disabled={disabled}>
      <legend id={labelId} className="mb-2 text-sm">
        {v.label}
      </legend>
      {v.kind === 'choice' ? (
        <div className={`gap-2 ${inGrid ? 'grid grid-cols-2' : 'flex flex-wrap'}`}>
          {v.choices.map((c) => {
            const on = current[v.fact] === c.value
            return (
              <button key={c.label} type="button" aria-pressed={on} onClick={() => onPick(c.value)} className={choiceClass(on, inGrid)}>
                <ChoiceLabel text={c.label} />
              </button>
            )
          })}
        </div>
      ) : (
        <div className="flex items-center gap-2">
          <input
            inputMode="decimal"
            aria-labelledby={labelId}
            value={typed?.text ?? ''}
            onChange={(e) => onType({ text: e.target.value, unit })}
            className="min-h-11 w-[88px] rounded-lg border-2 border-stamp bg-sheet px-3 text-[17px] font-bold"
          />
          {v.kind === 'temperature' && (
            <div role="group" aria-label="Unit" className="flex overflow-hidden rounded-lg border border-control">
              {(['F', 'C'] as const).map((u) => {
                const on = unit === u
                return (
                  <button
                    key={u}
                    type="button"
                    aria-pressed={on}
                    onClick={() => onType({ text: typed?.text ?? '', unit: u })}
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
      {v.help && showHelp && <p className="rounded-lg bg-paper px-3 py-2.5 text-[13px] leading-[1.45] text-ink-soft">{v.help}</p>}
    </fieldset>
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
