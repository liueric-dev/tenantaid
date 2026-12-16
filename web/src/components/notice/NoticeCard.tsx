import { CircleMinus, House, Phone } from 'lucide-react'
import type { ReactNode } from 'react'
import type { Finding } from '../../api'
import { answerLabel } from '../../answers'
import { CLASS_ON_NOTICE, FACT_LABELS, LEGAL_AID_TEL, LEGAL_HELP, PROBLEM_TITLES, scenarioTitle } from '../../copy'
import { ClassMark, ClassOptions, NeutralMark } from './ClassMark'
import { DeadlineBlock, DeadlinesByClass } from './DeadlineBlock'
import { QuoteBlock, QuotesLoading, QuoteUnchecked } from './QuoteBlock'
import { RightsBlock } from './RightsBlock'
import { RuleLine } from './RuleLine'

// The steps a tenant takes first, from the row's next_steps: write to the landlord, report it to 311, gather evidence.
const FIRST_STEPS = ['A1', 'A2', 'B3']

const MEANING_COLOUR: Record<string, string> = { A: 'text-class-a', B: 'text-class-b-text', C: 'text-class-c-text' }

// The tenant's own facts on the card: "Your reading: 104°F".
function tenantFacts(f: Finding): string[] {
  return f.facts_used
    .filter((u) => (u.source === 'answer' || u.source === 'your description') && FACT_LABELS[u.name])
    .map((u) => {
      const l = FACT_LABELS[u.name]
      const picked = u.source === 'answer' ? answerLabel(u.name, u.value) : null
      return `${l.label}: ${picked ?? `${l.prefix ?? ''}${u.value}${l.unit}`}`
    })
}

function Head({ mark, title, line, extra }: { mark: ReactNode; title: string; line: ReactNode; extra?: string[] }) {
  return (
    <div className="flex items-start gap-3.5 px-4 pt-4 pb-3">
      {mark}
      <div className="min-w-0">
        <h2 className="text-[19px] leading-tight font-[750]">{title}</h2>
        <div className="mt-1 text-sm font-semibold">{line}</div>
        {extra?.map((e) => (
          <div key={e} className="mt-1 text-[13px] text-ink-soft">
            {e}
          </div>
        ))}
      </div>
    </div>
  )
}

// Component 7: one card, a variant per outcome. Class, deadline and quotes come straight from the API; nothing here
// is written by a model except the row's checked explanation.
// `quoteFailed`: /api/explain failed, so the card says the quote couldn't be checked instead of showing none.
export function NoticeCard({
  finding: f,
  explaining,
  quoteFailed,
  actions,
}: {
  finding: Finding
  explaining?: boolean
  quoteFailed?: boolean
  actions?: ReactNode
}) {
  const title = scenarioTitle(f.scenario, PROBLEM_TITLES[f.problem_type] ?? f.title)
  const quote = f.citations[0]
  const quotes = explaining ? <QuotesLoading /> : quote ? <QuoteBlock citation={quote} /> : quoteFailed ? <QuoteUnchecked /> : null
  const card = 'notice-in overflow-hidden rounded-xl border border-rule bg-sheet'

  if (f.outcome === 'violation' && f.class) {
    return (
      <article className={card} aria-label={`Notice: class ${f.class}`}>
        <Head
          mark={<ClassMark cls={f.class} />}
          title={title}
          line={<span className={meaningColour(f.class)}>{CLASS_ON_NOTICE[f.class]}</span>}
          extra={tenantFacts(f)}
        />
        <DeadlineBlock deadline={f.deadline} />
        {quotes}
        <RuleLine finding={f} />
        {!explaining && <RightsBlock rights={f.explanation?.tenant_rights} />}
        {actions && <div className="px-4 pb-4">{actions}</div>}
      </article>
    )
  }

  if (f.outcome === 'inspector_decides') {
    const classes = f.class_options ?? []
    return (
      <article className={card} aria-label="Notice: a violation, class set by HPD's inspector">
        <Head mark={<ClassOptions classes={classes} />} title={title} line={<span className="text-ink-soft">A violation. HPD's inspector picks the class.</span>} extra={tenantFacts(f)} />
        <DeadlinesByClass text={f.deadline?.text} classes={classes} />
        {quotes}
        <RuleLine finding={f} />
        {!explaining && <RightsBlock rights={f.explanation?.tenant_rights} />}
        {actions && <div className="px-4 pb-4">{actions}</div>}
      </article>
    )
  }

  if (f.outcome === 'not_landlord_responsibility') {
    return (
      <article className={card} aria-label="Notice: usually yours to fix">
        <Head mark={<NeutralMark><House size={28} aria-hidden /></NeutralMark>} title={title} line={<span className="text-ink-soft">Usually yours to fix</span>} />
        {f.explanation?.summary && <p className="px-4 pb-3.5 text-sm leading-normal text-ink-2">{f.explanation.summary}</p>}
        {quotes}
        <RuleLine finding={f} />
        {actions && <div className="px-4 pb-4">{actions}</div>}
      </article>
    )
  }

  if (f.outcome === 'no_violation') {
    return (
      <article className={card} aria-label="Notice: not a violation">
        <Head mark={<NeutralMark tone="stamp"><CircleMinus size={28} aria-hidden /></NeutralMark>} title={title} line={<span className="text-ink-soft">Not a violation right now</span>} extra={tenantFacts(f)} />
        {f.explanation?.summary && <p className="px-4 pb-3.5 text-sm leading-normal text-ink-2">{f.explanation.summary}</p>}
        {quotes}
        <RuleLine finding={f} />
        {actions && <div className="px-4 pb-4">{actions}</div>}
      </article>
    )
  }

  // not_settled: no rule settles it, or the row says the law is unsettled. Say so and give the actions only.
  return (
    <article className={card} aria-label="Notice: the law doesn't settle this">
      <Head mark={<NeutralMark>?</NeutralMark>} title={title} line={<span className="text-ink-soft">The law doesn't settle this one</span>} extra={tenantFacts(f)} />
      <p className="px-4 pb-3.5 text-sm leading-normal text-ink-2">
        The law isn't clear about your situation, so I won't guess. An HPD inspector or a lawyer can decide.
      </p>
      <div className="flex flex-col gap-2 bg-paper px-4 py-3 text-sm">
        <h3 className="text-[13px] font-bold">What you can still do</h3>
        <ul className="flex list-disc flex-col gap-1 pl-5">
          {f.next_steps
            .filter((s) => FIRST_STEPS.includes(s.code))
            .map((s) => (
              <li key={s.code}>{s.title}</li>
            ))}
          {!f.next_steps.some((s) => s.code === 'A2') && <li>Report it to 311, so an HPD inspector can look.</li>}
        </ul>
        <a
          href={`tel:${LEGAL_AID_TEL}`}
          className="mt-1 inline-flex min-h-11 items-center gap-2 self-start rounded-[22px] border border-control bg-sheet px-3.5 text-sm text-ink no-underline hover:border-ink"
        >
          <Phone size={16} aria-hidden /> Call Legal Aid, free
        </a>
        <p className="text-ink-soft">{LEGAL_HELP}</p>
      </div>
      <RuleLine finding={f} />
      {actions && <div className="px-4 pb-4">{actions}</div>}
    </article>
  )
}

const meaningColour = (cls: string) => MEANING_COLOUR[cls] ?? 'text-ink-soft'
