// The letter and 311 (build-spec components 12–14; Letter.dc.html; Task 017): LetterForm, LetterView, SendStatus and
// Report311Card. The letter and the 311 text come from /api/letter, drafted by code; the tenant sends both.
import { ExternalLink, Phone, Printer } from 'lucide-react'
import { useId, useState, type FormEvent, type ReactNode } from 'react'
import { LETTER } from '../copy'
import type { Issue } from '../state/types'
import { agentLine, dayLabel, todayYmd } from '../tracking'
import { CopyButton, Spinner } from './ui'

const input = 'min-h-11 w-full rounded-lg border border-control-strong bg-sheet px-3 text-[15px] font-normal text-ink focus:border-stamp'
const pill = 'inline-flex min-h-11 items-center gap-2 rounded-[22px] border border-control bg-sheet px-4 text-sm text-ink hover:border-ink disabled:opacity-60'
const primary = 'inline-flex min-h-12 items-center justify-center gap-2 rounded-[10px] bg-stamp px-5 text-[15px] font-bold text-sheet hover:bg-stamp-dark disabled:opacity-50'
const choice = (on: boolean) =>
  `min-h-11 rounded-[10px] border px-4 text-[15px] ${on ? 'border-stamp bg-stamp-tint font-bold text-stamp-dark' : 'border-control bg-sheet text-ink hover:border-ink'}`

export function Section({ id, n, title, children }: { id?: string; n: number; title: string; children: ReactNode }) {
  const h = useId()
  return (
    <section id={id} aria-labelledby={h} className="flex scroll-mt-4 flex-col gap-3 rounded-xl border border-rule bg-sheet p-4">
      <h2 id={h} className="text-[19px] font-bold">
        {n}. {title}
      </h2>
      {children}
    </section>
  )
}

function TextField(props: { label: string; value: string; onChange: (v: string) => void; hint?: ReactNode; placeholder?: string; maxLength?: number; autoComplete?: string; type?: string; min?: string; max?: string; narrow?: boolean }) {
  const { label, value, onChange, hint, narrow, ...rest } = props
  return (
    <label className="flex flex-col gap-1.5 text-sm font-semibold">
      {label}
      <input {...rest} value={value} onChange={(e) => onChange(e.target.value)} className={narrow ? `${input} max-w-[160px]` : input} />
      {hint && <span className="text-[13px] font-normal text-ink-soft">{hint}</span>}
    </label>
  )
}

export type LetterInputs = { tenant_name: string; apartment: string; availability: string; mailing_address: string; fix_by: string }

// Component 13, the form. `agent`: the managing agent HPD lists, filled in as the mailing address.
export function LetterForm({
  initial,
  agent,
  hasLetter,
  busy,
  onSubmit,
}: {
  initial: LetterInputs
  agent: { name: string; address: string } | null
  hasLetter: boolean
  busy: boolean
  onSubmit: (inputs: LetterInputs) => void
}) {
  const [v, setV] = useState(initial)
  const set = (k: keyof LetterInputs) => (value: string) => setV({ ...v, [k]: value })
  const fromAgent = agent && v.mailing_address === agentLine(agent)
  const submit = (e: FormEvent) => {
    e.preventDefault()
    onSubmit(v)
  }
  return (
    <form onSubmit={submit} className="flex flex-col gap-3.5">
      <TextField label={LETTER.name} value={v.tenant_name} onChange={set('tenant_name')} autoComplete="name" maxLength={100} />
      <TextField label={LETTER.apartment} value={v.apartment} onChange={set('apartment')} narrow maxLength={20} />
      <TextField
        label={LETTER.availability}
        value={v.availability}
        onChange={set('availability')}
        placeholder={LETTER.availabilityPlaceholder}
        maxLength={120}
      />
      <TextField label={LETTER.fixBy} type="date" value={v.fix_by} onChange={set('fix_by')} min={todayYmd()} hint={LETTER.fixByHint} narrow />
      <TextField
        label={LETTER.mailing}
        value={v.mailing_address}
        onChange={set('mailing_address')}
        placeholder={LETTER.mailingPlaceholder}
        maxLength={200}
        autoComplete="off"
        hint={fromAgent ? `${LETTER.mailingFromHpd(agent.name)} ${LETTER.mailingHint}` : LETTER.mailingHint}
      />
      {hasLetter && <p className="text-[13px] text-ink-soft">{LETTER.refillNote}</p>}
      <button type="submit" disabled={busy} className={primary}>
        {busy && <Spinner />}
        {hasLetter ? LETTER.refill : LETTER.fill}
      </button>
    </form>
  )
}

// Component 13, the letter: exactly as returned (or as the tenant edited it), in the serif face, with Edit / Copy /
// PDF. PDF prints the letter alone (index.css); the browser's print dialog saves it as a PDF.
export function LetterView({ text, onSave }: { text: string; onSave: (text: string) => void }) {
  const [editing, setEditing] = useState<string | null>(null)
  const blanks = /\[[^\]]+\]/.test(text)
  return (
    <div className="flex flex-col gap-3">
      <article aria-label={LETTER.letterLabel} className="print-letter rounded-lg border border-rule bg-white p-4">
        <div className="mb-3 flex items-center justify-between gap-2 print:hidden">
          <h3 className="text-sm font-bold text-ink-muted">{LETTER.letterLabel}</h3>
          <span className="rounded-full border border-amber-border bg-amber-tint px-2.5 py-0.5 text-xs font-bold text-amber-text">{LETTER.draft}</span>
        </div>
        {editing === null ? (
          <p className="font-serif text-[15px] leading-[1.6] whitespace-pre-wrap text-ink-2">{text}</p>
        ) : (
          <label className="block">
            <span className="sr-only">{LETTER.letterLabel}</span>
            <textarea
              value={editing}
              onChange={(e) => setEditing(e.target.value)}
              rows={20}
              className="w-full rounded-md border border-control-strong bg-sheet p-2 font-serif text-[15px] leading-[1.6] text-ink-2 focus:border-stamp"
            />
          </label>
        )}
      </article>
      {blanks && editing === null && <p className="text-sm text-amber-text">{LETTER.blanks}</p>}
      <p className="text-[15px] font-semibold">{LETTER.yourLetter}</p>
      {editing === null ? (
        <div className="flex flex-wrap gap-2" aria-live="polite">
          <button type="button" className={pill} onClick={() => setEditing(text)}>
            {LETTER.edit}
          </button>
          <CopyButton text={text} label={LETTER.copy} className={pill} />
          <button type="button" className={pill} onClick={() => window.print()} aria-describedby="pdf-hint">
            <Printer size={16} aria-hidden /> {LETTER.pdf}
          </button>
          <p id="pdf-hint" className="basis-full text-[13px] text-ink-muted">
            {LETTER.pdfHint}
          </p>
        </div>
      ) : (
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            className={primary}
            onClick={() => {
              onSave(editing)
              setEditing(null)
            }}
          >
            {LETTER.save}
          </button>
          <button type="button" className={pill} onClick={() => setEditing(null)}>
            {LETTER.cancel}
          </button>
        </div>
      )}
    </div>
  )
}

// Two answers with aria-pressed, nothing chosen until the tenant picks.
function TwoChoices({ label, no, yes, value, onPick }: { label: string; no: string; yes: string; value: 'no' | 'yes' | null; onPick: (v: 'no' | 'yes') => void }) {
  return (
    <div role="group" aria-label={label} className="flex flex-wrap gap-2">
      <button type="button" aria-pressed={value === 'no'} className={choice(value === 'no')} onClick={() => onPick('no')}>
        {no}
      </button>
      <button type="button" aria-pressed={value === 'yes'} className={choice(value === 'yes')} onClick={() => onPick('yes')}>
        {yes}
      </button>
    </div>
  )
}

// Component 14: whether the letter went out, and when and how, for the timeline.
export function SendStatus({ sent, onChange }: { sent: false | { date: string; method: string }; onChange: (sent: false | { date: string; method: string }) => void }) {
  const [pick, setPick] = useState<'no' | 'yes' | null>(sent ? 'yes' : null)
  const [editing, setEditing] = useState(!sent)
  const [date, setDate] = useState(sent ? sent.date : todayYmd())
  const [method, setMethod] = useState(sent ? sent.method : '')
  const methodLabel = useId()
  return (
    <div className="flex flex-col gap-3 border-t border-rule-soft pt-3">
      <h3 className="text-[15px] font-bold">{LETTER.deliveryTitle}</h3>
      <p className="text-sm leading-normal text-ink-soft">{LETTER.delivery}</p>
      {sent && !editing ? (
        <div className="flex flex-wrap items-center gap-3">
          <p className="text-[15px] font-semibold text-stamp-dark">{LETTER.sentLine(dayLabel(sent.date), sent.method)}</p>
          <button type="button" className={pill} onClick={() => setEditing(true)}>
            {LETTER.change}
          </button>
        </div>
      ) : (
        <>
          <TwoChoices
            label={LETTER.deliveryTitle}
            no={LETTER.notSent}
            yes={LETTER.sent}
            value={pick}
            onPick={(v) => {
              setPick(v)
              if (v === 'no' && sent) onChange(false)
            }}
          />
          {pick === 'yes' && (
            <form
              className="flex flex-col gap-3"
              onSubmit={(e) => {
                e.preventDefault()
                if (!date || !method) return
                onChange({ date, method })
                setEditing(false)
              }}
            >
              <p className="text-[15px]">{LETTER.sentAsk}</p>
              <TextField label={LETTER.sentOn} type="date" value={date} onChange={setDate} max={todayYmd()} narrow />
              <div role="group" aria-labelledby={methodLabel} className="flex flex-col gap-1.5">
                <span id={methodLabel} className="text-sm font-semibold">
                  How
                </span>
                <div className="flex flex-wrap gap-2">
                  {LETTER.methods.map((m) => (
                    <button key={m} type="button" aria-pressed={method === m} className={choice(method === m)} onClick={() => setMethod(m)}>
                      {m}
                    </button>
                  ))}
                </div>
              </div>
              <button type="submit" disabled={!date || !method} className={`${primary} self-start`}>
                {LETTER.save}
              </button>
            </form>
          )}
        </>
      )}
    </div>
  )
}

// Component 12: the 311 text to copy, the ways to reach 311, and what the tenant tells the app afterwards.
export function Report311Card({
  complaint,
  loading,
  onChange,
}: {
  complaint: Issue['complaint_311']
  loading: boolean
  onChange: (patch: { number?: string; filed_at?: string | null }) => void
}) {
  const filed = complaint?.filed_at ?? null
  const [pick, setPick] = useState<'no' | 'yes' | null>(filed ? 'yes' : null)
  const [date, setDate] = useState(filed ?? todayYmd())
  const [number, setNumber] = useState(complaint?.number ?? '')
  return (
    <div className="flex flex-col gap-3">
      <p className="text-[15px] leading-normal text-ink-2">{LETTER.why311}</p>
      <p className="text-sm text-ink-soft">{LETTER.textFor311}</p>
      <div className="rounded-lg border border-rule bg-paper p-3 text-[15px] leading-normal whitespace-pre-wrap">
        {complaint ? complaint.text : loading ? <Spinner /> : null}
      </div>
      <div className="flex flex-wrap gap-2" aria-live="polite">
        {complaint && <CopyButton text={complaint.text} label={LETTER.copyText} className={pill} />}
        <a href="tel:311" className={pill}>
          <Phone size={16} aria-hidden /> {LETTER.call311}
        </a>
        <a href={complaint?.article?.url ?? LETTER.online311Url} target="_blank" rel="noreferrer" className={pill}>
          {LETTER.online311} <ExternalLink size={15} aria-hidden />
          <span className="sr-only">(opens in a new tab)</span>
        </a>
      </div>
      {complaint?.article && <p className="text-[13px] text-ink-soft">{LETTER.opens311Page(complaint.article.title)}</p>}
      <div className="flex flex-col gap-3 border-t border-rule-soft pt-3">
        {filed && <p className="text-[15px] font-semibold text-stamp-dark">{LETTER.reportedLine(dayLabel(filed))}</p>}
        {!filed && (
          <TwoChoices
            label={LETTER.report311Heading}
            no={LETTER.notReported}
            yes={LETTER.reported}
            value={pick}
            onPick={setPick}
          />
        )}
        {(filed || pick === 'yes') && (
          <form
            className="flex flex-col gap-3"
            onSubmit={(e) => {
              e.preventDefault()
              onChange({ number: number.trim(), filed_at: filed ?? date })
            }}
          >
            {!filed && <TextField label={LETTER.reportedOn} type="date" value={date} onChange={setDate} max={todayYmd()} narrow />}
            <TextField label={LETTER.number} value={number} onChange={setNumber} placeholder={LETTER.numberPlaceholder} maxLength={40} />
            <button type="submit" disabled={!filed && !date} className={`${primary} self-start`}>
              {filed ? LETTER.saveNumber : LETTER.save}
            </button>
          </form>
        )}
      </div>
    </div>
  )
}
