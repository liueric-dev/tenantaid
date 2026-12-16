// "311 and the letter" (Letter.dc.html; Task 017), at #/issue/<id>/letter. The landlord comes first and 311 second,
// as HPD and 311 both say (copy.ts, LETTER); the 311 card works at any time.
import { useEffect, useRef, useState } from 'react'
import { ApiError, draftLetter, type Letter, type LetterInput } from '../api'
import { IssueHeader } from '../components/IssueHeader'
import { LetterForm, LetterView, Report311Card, Section, SendStatus, type LetterInputs } from '../components/Letter'
import { LETTER, NEVER_CONTACTS } from '../copy'
import type { Home, Issue, LetterDetails } from '../state/types'
import { actions, agentLine } from '../tracking'

type Props = {
  issue: Issue
  home: Home | null
  subtitle?: string
  focus311?: boolean // opened from "Report it to 311"
  onBack: () => void
  onUpdate: (patch: Partial<Issue>) => void
  onHome: (patch: Partial<Home>) => void // keep what the tenant typed: the apartment, if the home has none, and the letter details
}

// Only what the tenant filled in; a blank leaves the API's own placeholder (or, for the address, HPD's agent).
const filled = (v: LetterInputs): LetterInput =>
  Object.fromEntries(Object.entries(v).map(([k, x]) => [k, x.trim()]).filter(([, x]) => x)) as LetterInput

// The first finding's 311 article (Task 019); the page is for one issue, so one finding.
const article = (r: Letter) => (r.articles_311?.[0] ? { title: r.articles_311[0].title, url: r.articles_311[0].url } : null)

const failure = (e: unknown) => (e instanceof ApiError && e.status === 400 ? e.message : LETTER.draftFailed)

export function LetterPage({ issue, home, subtitle, focus311, onBack, onUpdate, onHome }: Props) {
  const analysis = issue.analysis
  const can = actions(issue)
  const agent = home?.building.managing_agent ?? analysis?.building?.managing_agent ?? null
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [showForm, setShowForm] = useState(!issue.letter)
  const [loading311, setLoading311] = useState(false)

  // The 311 text comes with the letter from /api/letter; fetch it once when the page opens. A record saved before
  // Task 019 has the text but no article: fetch once more for the article, keeping what was saved.
  const asked = useRef(false)
  const live = useRef({ onUpdate })
  const saved311 = useRef(issue.complaint_311)
  useEffect(() => {
    live.current = { onUpdate }
    saved311.current = issue.complaint_311
  })
  const needs311 = (!issue.complaint_311 || issue.complaint_311.article === undefined) && Boolean(analysis) && can.report311
  useEffect(() => {
    if (!needs311 || !analysis || asked.current) return
    asked.current = true
    setLoading311(true)
    draftLetter(analysis, home?.apartment ? { apartment: home.apartment } : {})
      .then((r) =>
        live.current.onUpdate({
          complaint_311: { text: r.complaint_311, number: '', filed_at: null, ...saved311.current, article: article(r) },
        }),
      )
      .catch((e) => setError(failure(e)))
      .finally(() => setLoading311(false))
  }, [needs311, analysis, home?.apartment])

  useEffect(() => {
    // after the shell's move to the top of a newly opened screen
    if (focus311) requestAnimationFrame(() => document.getElementById('report-311')?.scrollIntoView({ block: 'start' }))
  }, [focus311])

  const fill = async (inputs: LetterInputs) => {
    if (!analysis) return
    setBusy(true)
    setError(null)
    try {
      const r = await draftLetter(analysis, filled(inputs))
      onUpdate({
        letter: { text: r.letter, sent: issue.letter?.sent ?? false, ...(inputs.fix_by.trim() ? { fix_by: inputs.fix_by.trim() } : {}) },
        complaint_311: { number: '', filed_at: null, ...issue.complaint_311, text: r.complaint_311, article: article(r) },
      })
      const details: LetterDetails = {
        tenant_name: inputs.tenant_name.trim(),
        availability: inputs.availability.trim(),
        mailing_address: inputs.mailing_address.trim(),
      }
      if (home) onHome({ letter_details: details, ...(!home.apartment && inputs.apartment.trim() ? { apartment: inputs.apartment.trim() } : {}) })
      setShowForm(false)
    } catch (e) {
      setError(failure(e))
    } finally {
      setBusy(false)
    }
  }

  const kept = home?.letter_details
  const initial: LetterInputs = {
    tenant_name: kept?.tenant_name ?? '',
    apartment: home?.apartment ?? '',
    availability: kept?.availability ?? '',
    mailing_address: kept?.mailing_address || (agent ? agentLine(agent) : ''),
    fix_by: issue.letter?.fix_by ?? '',
  }
  let n = 0
  return (
    <div className="flex min-h-dvh flex-col">
      <IssueHeader title={LETTER.title} subtitle={subtitle} onBack={onBack} backLabel="Back to the issue" />
      <main className="flex flex-1 flex-col gap-3.5 p-4">
        <p className="text-[15px] leading-normal">{LETTER.order}</p>
        <p className="text-sm text-ink-soft">{NEVER_CONTACTS}</p>
        {error && (
          <p role="alert" className="rounded-lg border border-red-border bg-class-c-tint px-3 py-2 text-sm text-class-c-text">
            {error}
          </p>
        )}
        {can.letter && (
          <Section n={++n} title={LETTER.letterHeading}>
            {showForm ? (
              <LetterForm initial={initial} agent={agent} hasLetter={Boolean(issue.letter)} busy={busy} onSubmit={fill} />
            ) : (
              <button
                type="button"
                onClick={() => setShowForm(true)}
                className="min-h-11 self-start text-sm text-stamp-dark underline underline-offset-2"
              >
                {LETTER.changeDetails}
              </button>
            )}
            {issue.letter && (
              <>
                <LetterView text={issue.letter.text} onSave={(text) => onUpdate({ letter: { ...issue.letter!, text } })} />
                <SendStatus sent={issue.letter.sent} onChange={(sent) => onUpdate({ letter: { ...issue.letter!, sent } })} />
              </>
            )}
          </Section>
        )}
        {can.report311 && (
          <Section id="report-311" n={++n} title={LETTER.report311Heading}>
            <Report311Card
              complaint={issue.complaint_311}
              loading={loading311}
              onChange={(patch) => onUpdate({ complaint_311: { text: '', number: '', filed_at: null, ...issue.complaint_311, ...patch } })}
            />
          </Section>
        )}
      </main>
    </div>
  )
}
