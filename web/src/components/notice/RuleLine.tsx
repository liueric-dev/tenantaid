import { ChevronDown } from 'lucide-react'
import { useId, useState } from 'react'
import type { Finding } from '../../api'
import { BUILDING_KIND } from '../../api'
import { answerLabel } from '../../answers'
import { RULE_FACT_LABELS, WINDOW_PROBLEM } from '../../copy'

const SOURCE: Record<string, string> = {
  answer: 'your answer',
  'your description': 'what you wrote',
  photo: 'the photo',
  building: "the city's building records",
  weather: 'National Weather Service, Central Park',
  derived: 'the date and time',
  assumed: 'assumed',
  records: "HPD's records",
}

function value(name: string, v: unknown, source: string): string {
  if (name === 'window_problem') return WINDOW_PROBLEM[String(v)] ?? String(v) // the card's choice is a sentence
  const picked = source === 'answer' ? answerLabel(name, v) : null
  if (picked) return picked
  if (typeof v === 'boolean') return v ? 'Yes' : 'No'
  if (name === 'building_kind' && typeof v === 'string') return BUILDING_KIND[v] ?? v
  if (name === 'hour' && typeof v === 'number') {
    const h = Math.floor(v)
    const m = Math.round((v - h) * 60)
    return `${((h + 11) % 12) + 1}:${String(m).padStart(2, '0')} ${h < 12 ? 'a.m.' : 'p.m.'}`
  }
  if (name.endsWith('_temp_f')) return `${v}°F`
  if (name === 'hhw_problem') return v === 'hot_water' ? 'Hot water' : 'Heat'
  return String(v)
}

// "Decided by rule, not AI · rule EO-064", opening to the facts the rule used and where each came from.
export function RuleLine({ finding }: { finding: Finding }) {
  const [open, setOpen] = useState(false)
  const id = useId()
  if (!finding.rule_id) return null
  return (
    <div className="mx-4 border-t border-[#e3e9e5] pt-1 pb-2 text-[13px] text-ink-soft">
      <button
        type="button"
        aria-expanded={open}
        aria-controls={id}
        onClick={() => setOpen(!open)}
        className="flex min-h-11 w-full items-center justify-between gap-2 text-left"
      >
        <span>
          <span className="font-bold">Decided by rule, not AI</span> · rule {finding.rule_id}
        </span>
        <ChevronDown size={16} aria-hidden className={`transition-transform motion-reduce:transition-none ${open ? 'rotate-180' : ''}`} />
      </button>
      {open && (
        <dl id={id} className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-3 gap-y-1 pb-2">
          {finding.facts_used.map((f) => (
            <div key={f.name} className="contents">
              <dt className="text-ink-muted">{RULE_FACT_LABELS[f.name] ?? f.label}</dt>
              <dd className="m-0">
                <span className="font-semibold text-ink">{value(f.name, f.value, f.source)}</span>{' '}
                <span className="text-ink-muted">· {SOURCE[f.source] ?? f.source}</span>
              </dd>
            </div>
          ))}
        </dl>
      )}
    </div>
  )
}
