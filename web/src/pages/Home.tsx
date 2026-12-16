import { ArrowUp, Camera, House } from 'lucide-react'
import { useId, useState, type FormEvent } from 'react'
import { AppHeader } from '../components/AppHeader'
import { MAX_MESSAGE } from '../components/Composer'
import { FixedRow, IssueRow } from '../components/IssueRow'
import { usePhotoInput } from '../components/PhotoInput'
import { DISCLAIMER, HOME } from '../copy'
import { sortIssues } from '../issues'
import type { Home as HomeRecord, Issue } from '../state/types'

type Props = {
  home: HomeRecord | null
  issues: Issue[] // the listed ones (issues.ts, isListed)
  onStart: (text: string) => void
  onPhoto: (file: File) => void
  onOpen: (id: string) => void
  onReopen: (id: string) => void
  onHowItWorks: () => void
}

// A description or a photo that starts a new issue (HomeCases.dc.html puts the photo button in the field).
function NewIssue({
  onStart,
  onPhoto,
  label,
  placeholder,
  help,
  boxed,
}: {
  onStart: (text: string) => void
  onPhoto: (file: File) => void
  label: string
  placeholder: string
  help?: string
  boxed: boolean // its own card (HomeCases), or a field inside the empty home's card (EmptyHome)
}) {
  const [text, setText] = useState('')
  const id = useId()
  const picker = usePhotoInput(onPhoto)
  const tooLong = text.trim().length > MAX_MESSAGE
  const submit = (e: FormEvent) => {
    e.preventDefault()
    const t = text.trim()
    if (!t || tooLong) return
    setText('')
    onStart(t)
  }
  const field = (
    <div className={`flex items-center gap-2 ${boxed ? '' : 'rounded-xl border border-control bg-sheet py-1 pr-1 pl-3 focus-within:border-stamp'}`}>
      <input
        id={id}
        value={text}
        onChange={(e) => setText(e.target.value)}
        placeholder={placeholder}
        aria-invalid={tooLong || undefined}
        className="min-w-0 flex-1 bg-transparent py-2.5 text-[15px] text-ink outline-none placeholder:text-ink-muted"
      />
      <button
        type="button"
        aria-label="Add a photo"
        onClick={picker.open}
        className="flex size-11 flex-none items-center justify-center rounded-[10px] bg-stamp-tint text-stamp-dark"
      >
        <Camera size={20} aria-hidden />
      </button>
      {picker.input}
      <button
        type="submit"
        aria-label="Send"
        disabled={!text.trim() || tooLong}
        className="flex size-11 flex-none items-center justify-center rounded-[10px] bg-stamp text-sheet hover:bg-stamp-dark disabled:opacity-50"
      >
        <ArrowUp size={20} aria-hidden />
      </button>
    </div>
  )
  return (
    <form onSubmit={submit} className={boxed ? 'flex flex-col gap-2 rounded-[14px] border border-control bg-sheet p-3.5 pb-2.5 focus-within:border-stamp' : 'flex flex-col gap-2'}>
      <label htmlFor={id} className={boxed ? 'text-sm font-semibold' : 'sr-only'}>
        {label}
      </label>
      {field}
      {tooLong && <p className="text-[13px] text-class-c-text">Keep it under {MAX_MESSAGE} characters.</p>}
      {help && <p className="text-xs text-[#55656e]">{help}</p>}
    </form>
  )
}

// Returning tenants land here (decisions.md): their issues, most urgent first, with a way to start a new one.
// Phone: HomeCases.dc.html; with nothing listed yet: EmptyHome.dc.html.
export function Home({ home, issues, onStart, onPhoto, onOpen, onReopen, onHowItWorks }: Props) {
  const open = sortIssues(issues.filter((i) => i.status === 'open'))
  const fixed = issues.filter((i) => i.status === 'fixed').sort((a, b) => (b.fixed_at ?? '').localeCompare(a.fixed_at ?? ''))
  const empty = issues.length === 0

  return (
    <div className="flex min-h-dvh flex-col">
      <AppHeader onHowItWorks={onHowItWorks} />
      <main className="flex flex-1 flex-col gap-[18px] px-5 pt-1 pb-5">
        <div>
          <h1 className="text-[30px] leading-[1.1] font-extrabold tracking-[-0.02em]">{HOME.title}</h1>
          {home && (
            <p className="mt-1.5 flex items-center gap-1.5 text-sm text-ink-muted">
              <House size={16} aria-hidden className="flex-none" />
              <span>
                {home.address}
                {home.apartment ? `, Apt ${home.apartment}` : ''}
              </span>
            </p>
          )}
        </div>

        {empty ? (
          <>
            <section className="flex flex-col gap-3.5 rounded-[14px] border border-rule bg-sheet px-5 py-6">
              <h2 className="text-xl leading-tight font-[750]">{HOME.emptyTitle}</h2>
              <p className="text-[15px] leading-normal text-ink-soft">{HOME.emptyBody}</p>
              <NewIssue onStart={onStart} onPhoto={onPhoto} label={HOME.emptyLabel} placeholder={HOME.emptyPlaceholder} boxed={false} />
            </section>
            <section aria-labelledby="can-check" className="flex flex-col gap-2.5">
              <h2 id="can-check" className="text-sm font-bold text-ink-muted">
                {HOME.canCheck}
              </h2>
              <ul className="grid grid-cols-2 gap-x-2 gap-y-2 text-sm">
                {HOME.canCheckList.map((t) => (
                  <li key={t} className="border-b border-rule-soft py-2">
                    {t}
                  </li>
                ))}
              </ul>
            </section>
          </>
        ) : (
          <>
            <NewIssue onStart={onStart} onPhoto={onPhoto} label={HOME.newLabel} placeholder={HOME.newPlaceholder} help={HOME.newHelp} boxed />
            {open.length > 0 && (
              <section aria-labelledby="open-issues" className="flex flex-col gap-2.5">
                <h2 id="open-issues" className="text-sm font-bold text-ink-muted">
                  {HOME.open}
                </h2>
                <ul className="flex flex-col gap-2.5">
                  {open.map((i) => (
                    <li key={i.id}>
                      <IssueRow issue={i} onOpen={() => onOpen(i.id)} />
                    </li>
                  ))}
                </ul>
              </section>
            )}
            {fixed.length > 0 && (
              <section aria-labelledby="fixed-issues" className="flex flex-col gap-2.5">
                <h2 id="fixed-issues" className="text-sm font-bold text-ink-muted">
                  {HOME.fixed}
                </h2>
                <ul className="flex flex-col gap-2.5">
                  {fixed.map((i) => (
                    <li key={i.id}>
                      <FixedRow issue={i} onOpen={() => onOpen(i.id)} onReopen={() => onReopen(i.id)} />
                    </li>
                  ))}
                </ul>
              </section>
            )}
          </>
        )}
      </main>
      <p className="px-4 pb-4 text-center text-xs text-[#55656e]">{DISCLAIMER}</p>
    </div>
  )
}
