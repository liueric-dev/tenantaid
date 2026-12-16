import { useEffect, useRef, useState } from 'react'
import type { Analysis, Answers, SafetyKind } from './api'
import { AddressCard, AddressLine } from './components/AddressCard'
import { EvidenceSaved, PhotoBubble, PhotoQualityNote } from './components/Evidence'
import { Message } from './components/Message'
import { NoticeCard } from './components/notice/NoticeCard'
import { PickProblem } from './components/PickProblem'
import { IssueRow } from './components/IssueRow'
import { QuestionCard, type QuestionGroup } from './components/QuestionCard'
import { SafetyAlert } from './components/SafetyAlert'
import { SuggestionChips, type Chip } from './components/SuggestionChips'
import { Timeline } from './components/Timeline'
import { WaitingSteps } from './components/WaitingSteps'
import { ACT, AGENT, CLASS_HEADER } from './copy'
import { findingOf, isListed, issueTitle } from './issues'
import { EvidencePage } from './pages/Evidence'
import { LetterPage } from './pages/Letter'
import { FirstVisit } from './pages/FirstVisit'
import { Home } from './pages/Home'
import { IssueThread } from './pages/IssueThread'
import { useStore } from './state/context'
import { item, newIssue } from './state/reducer'
import { StoreProvider } from './state/store'
import type { Issue, ThreadItem } from './state/types'
import { hashOf, parseHash, sameView, type View } from './route'
import { actions, isTracked } from './tracking'
import { useReport } from './useReport'


const RIGHTS = 'What are my rights?'

function Shell() {
  const [store, dispatch] = useStore()
  const report = useReport()
  const listed = store.issues.filter(isListed)
  // Returning tenants land on their issues; a first visit lands in the chat (decisions.md).
  const hasHome = listed.length > 0 || store.home !== null
  // The open screen follows the URL's hash (route.ts), so the browser's back button and a reload work.
  const [view, setView] = useState<View>(() => parseHash(window.location.hash))
  useEffect(() => {
    const onPop = () => setView(parseHash(window.location.hash))
    window.addEventListener('popstate', onPop)
    return () => window.removeEventListener('popstate', onPop)
  }, [])
  const viewKey = hashOf(view)
  useEffect(() => {
    if (parseHash(viewKey).name !== 'issue') window.scrollTo(0, 0) // a thread scrolls to its own end
  }, [viewKey])
  // Each screen the tenant moves to is a step in the browser's history; `replace` moves without adding one.
  const go = (to: View, replace = false) => {
    if (!sameView(to, view)) {
      const url = hashOf(to) || window.location.pathname + window.location.search
      if (replace) window.history.replaceState({ app: true }, '', url)
      else window.history.pushState({ app: true }, '', url)
    }
    setView(to)
  }
  // An issue in the URL that isn't here any more (unconfirmed, dropped on reload): the URL moves to what is shown.
  const missing = (view.name === 'issue' || view.name === 'evidence' || view.name === 'letter') && !store.issues.some((i) => i.id === view.id)
  useEffect(() => {
    if (missing) window.history.replaceState(null, '', hasHome ? '#/issues' : window.location.pathname + window.location.search)
  }, [missing, hasHome, viewKey])
  // Back to the screen before when the tenant came from it in the app; otherwise to the list, or the first visit.
  const back = () => (window.history.state?.app ? window.history.back() : go({ name: hasHome ? 'home' : 'first' }, true))
  const open = (id: string) => go({ name: 'issue', id })
  const seeEvidence = (id: string) => go({ name: 'evidence', id })
  // "Report it to 311" opens the same page as the letter, at its 311 section.
  const [focus311, setFocus311] = useState(false)
  const seeLetter = (id: string, at311 = false) => {
    setFocus311(at311)
    go({ name: 'letter', id })
  }


  // An issue opened after a reload that cut its quote check short gets the check once more.
  // Only on opening: a notice that arrives while the issue is open starts its own check.
  const rechecked = useRef(new Set<string>())
  const live = useRef({ store, report })
  useEffect(() => {
    live.current = { store, report }
  })
  const openId = view.name === 'issue' ? view.id : null
  useEffect(() => {
    if (!openId || rechecked.current.has(openId)) return
    rechecked.current.add(openId)
    const issue = live.current.store.issues.find((i) => i.id === openId)
    const f = issue && findingOf(issue)
    if (issue && !issue.sample && f && f.outcome !== 'needs_answer' && !f.explanation && issue.thread.some((t) => t.kind === 'notice'))
      live.current.report.recheck(openId)
  }, [openId])

  // The sample case: a saved response for hot water at 104°F, with no building (the demo's building facts are made up).
  const openSample = async () => {
    const existing = store.issues.find((i) => i.sample)
    if (existing) return open(existing.id)
    const analysis = (await fetch('/sample-case.json').then((r) => r.json())) as Analysis
    const issue = newIssue({
      id: crypto.randomUUID(),
      sample: true,
      problem_type: 'heat-hot-water',
      title: 'Sample: hot water',
      analysis,
      thread: [item('tenant', 'text', { text: 'My hot water is only warm. The thermometer reads 104°F at the kitchen sink.' }), item('agent', 'notice')],
    })
    dispatch({ type: 'add_issue', issue })
    open(issue.id)
  }

  if (view.name === 'evidence') {
    const issue = store.issues.find((i) => i.id === view.id)
    if (issue)
      return (
        <EvidencePage
          issue={issue}
          subtitle={[issueTitle(issue), subtitle(findingOf(issue) ?? undefined, undefined)].filter(Boolean).join(' · ')}
          // back to the issue: the step before in the app, or the issue itself when the page was opened directly
          onBack={() => (window.history.state?.app ? window.history.back() : go({ name: 'issue', id: issue.id }, true))}
          work={report.work[issue.id]}
          failed={report.failed[issue.id]}
          onPhoto={(file) => report.attach(issue.id, file)}
          onChange={(evidenceId, patch) => dispatch({ type: 'patch_evidence', issueId: issue.id, evidenceId, patch })}
        />
      )
  }

  if (view.name === 'letter') {
    const issue = store.issues.find((i) => i.id === view.id)
    if (issue && !issue.sample)
      return (
        <LetterPage
          issue={issue}
          home={store.home}
          focus311={focus311}
          subtitle={[issueTitle(issue), subtitle(findingOf(issue) ?? undefined, store.home?.apartment)].filter(Boolean).join(' · ')}
          onBack={() => (window.history.state?.app ? window.history.back() : go({ name: 'issue', id: issue.id }, true))}
          onUpdate={(patch) => dispatch({ type: 'update_issue', issueId: issue.id, patch })}
          onApartment={(apartment) => store.home && dispatch({ type: 'set_home', home: { ...store.home, apartment } })}
        />
      )
  }

  if (view.name === 'issue') {
    const issue = store.issues.find((i) => i.id === view.id)
    if (issue) {
      const work = report.work[issue.id]
      const failed = report.failed[issue.id]
      const finding = issue.analysis?.findings[0]
      const lastNotice = issue.thread.findLastIndex((t) => t.kind === 'notice')
      const lastSaved = issue.thread.findLastIndex((t) => t.kind === 'evidence_saved')
      const busy = Boolean(work)
      const can = actions(issue) // the letter and 311, for an outcome the API drafts a letter for
      // The weak-photo note, for an issue reported with a photo (component 11)
      const pq = issue.analysis?.photo ? issue.analysis.photo_quality : null
      const weak = !issue.sample && pq && !pq.good_for_evidence && pq.retake_requests.length ? pq : null

      const renderItem = (t: ThreadItem, n: number) => {
        switch (t.kind) {
          case 'questions':
            return (
              <QuestionCard
                groups={t.payload.groups as QuestionGroup[]}
                retake={t.payload.retake as string | null}
                answered={(t.payload.answered as Answers | undefined) ?? null}
                sending={busy}
                onSubmit={(answers) => report.answer(issue.id, n, answers)}
              />
            )
          case 'address':
            if (t.payload.skipped) return <Message role="agent" text={AGENT.skippedBuilding} />
            if (t.payload.done && store.home) return <AddressLine home={store.home} onChange={() => report.changeAddress(issue.id, n)} />
            return (
              <AddressCard
                initial={store.home ?? undefined}
                onConfirm={(home) => report.confirmAddress(issue.id, n, home)}
                onSkip={() => report.skipAddress(issue.id, n)}
              />
            )
          case 'photo':
            return <PhotoBubble evidenceId={String(t.payload.evidence_id)} />
          case 'evidence_saved':
            return <EvidenceSaved count={issue.evidence.length} onSee={n === lastSaved ? () => seeEvidence(issue.id) : undefined} />
          case 'notice':
            if (n !== lastNotice || !finding) return null
            return (
              <div className="flex flex-col gap-3.5">
                <NoticeCard
                  finding={finding}
                  explaining={report.explaining[issue.id]}
                  quoteFailed={report.quoteFailed[issue.id]}
                  actions={
                    issue.sample ? undefined : (
                      <SuggestionChips
                        chips={[
                          ...(can.letter ? [{ label: ACT.letter, primary: true, onClick: () => seeLetter(issue.id) }] : []),
                          ...(can.report311 ? [{ label: ACT.report311, primary: !can.letter, onClick: () => seeLetter(issue.id, true) }] : []),
                          { label: RIGHTS, onClick: () => send(issue, RIGHTS), disabled: busy },
                        ]}
                      />
                    )
                  }
                />
                {!issue.sample && isTracked(issue) && <Timeline issue={issue} onOpen={(at311) => seeLetter(issue.id, at311)} />}
                {weak && (
                  <PhotoQualityNote
                    quality={weak}
                    added={issue.evidence.length > 1}
                    busy={busy}
                    onPhoto={(file) => report.attach(issue.id, file)}
                    onSee={() => seeEvidence(issue.id)}
                  />
                )}
              </div>
            )
          case 'issue_links':
            return (
              <div className="flex flex-col gap-2">
                {(t.payload.ids as string[]).map((id) => {
                  const other = store.issues.find((i) => i.id === id)
                  return other ? <IssueRow key={id} issue={other} compact onOpen={() => open(id)} /> : null
                })}
              </div>
            )
          case 'safety':
            return <SafetyAlert kind={t.payload.kind as SafetyKind} message={String(t.payload.message)} />
          case 'chips':
            return <SuggestionChips chips={chipsFor(issue, n, t.payload.chips as string[], busy || Boolean(t.payload.used))} />
          case 'pick':
            return <PickProblem disabled={busy} picked={t.payload.picked as string | undefined} onPick={(type) => report.pick(issue.id, type, n)} />
          default:
            return null
        }
      }

      const send = (i: Issue, text: string) => report.send(i.id, text)
      // Each chip works once: the thread moves on from it.
      const chipsFor = (i: Issue, index: number, names: string[], disabled: boolean): Chip[] => {
        const used = () => dispatch({ type: 'patch_item', issueId: i.id, index, payload: { used: true } })
        const chips: Record<string, Chip> = {
          ask: { label: 'Ask it as a question', primary: true, disabled, onClick: () => (used(), report.ask(i.id, i.note ?? '')) },
          pick: { label: 'Pick the problem yourself', disabled, onClick: () => (used(), report.showPicker(i.id)) },
          home: { label: 'Back to your issues', onClick: back }, // NothingFound.dc.html
        }
        return names.filter((name) => chips[name] && (name !== 'home' || hasHome)).map((name) => chips[name])
      }

      return (
        <IssueThread
          issue={issue}
          onBack={back}
          backLabel={hasHome ? 'Back to your issues' : 'Back'}
          sending={busy}
          subtitle={subtitle(finding, issue.sample ? undefined : store.home?.apartment)}
          onSend={(text) => send(issue, text)}
          onPhoto={(file) => report.sendPhoto(issue.id, file)}
          renderItem={renderItem}
          footer={
            work ? (
              <WaitingSteps steps={work.steps} slow={work.slow} onSkipBuilding={work.skip} />
            ) : failed ? (
              <div role="alert" className="flex flex-col gap-2">
                <Message role="agent" text={failed.message} />
                <SuggestionChips
                  chips={[
                    ...(failed.retry ? [{ label: 'Try again', primary: true, onClick: failed.retry }] : []),
                    ...(failed.pick ? [{ label: 'Pick the problem yourself', onClick: () => report.showPicker(issue.id) }] : []),
                  ]}
                />
              </div>
            ) : null
          }
        />
      )
    }
  }
  // The list once there is anything on it or a home saved; before that, the first visit. An issue that isn't
  // here any more (an unconfirmed one after a reload) lands here too.
  if (hasHome)
    return (
      <Home
        home={store.home}
        issues={listed}
        onStart={(text) => open(report.start(text))}
        onPhoto={(file) => open(report.startWithPhoto(file))}
        onOpen={open}
        onReopen={(id) => dispatch({ type: 'reopen', issueId: id })}
        onHowItWorks={() => undefined}
      />
    )
  return (
    <FirstVisit
      onStart={(text) => open(report.start(text))}
      onPhoto={(file) => open(report.startWithPhoto(file))}
      onHowItWorks={() => undefined}
      onSample={openSample}
    />
  )
}

// "Most serious (class C) · Apt 4B" (component 2).
function subtitle(f: Analysis['findings'][number] | undefined, apartment: string | undefined) {
  const cls = f?.outcome === 'violation' && f.class ? CLASS_HEADER[f.class] : null
  return [cls, apartment && `Apt ${apartment}`].filter(Boolean).join(' · ') || undefined
}

export default function App() {
  return (
    <StoreProvider>
      <div className="mx-auto max-w-[720px]">
        <Shell />
      </div>
    </StoreProvider>
  )
}
