import { useState } from 'react'
import type { Analysis, Answers, PossibleOutcome, Question, SafetyKind } from './api'
import { AddressCard, AddressLine } from './components/AddressCard'
import { Message } from './components/Message'
import { NoticeCard } from './components/notice/NoticeCard'
import { PickProblem } from './components/PickProblem'
import { QuestionCard } from './components/QuestionCard'
import { SafetyAlert } from './components/SafetyAlert'
import { SuggestionChips, type Chip } from './components/SuggestionChips'
import { WaitingSteps } from './components/WaitingSteps'
import { AGENT, CLASS_HEADER } from './copy'
import { FirstVisit } from './pages/FirstVisit'
import { IssueThread } from './pages/IssueThread'
import { useStore } from './state/context'
import { item, newIssue } from './state/reducer'
import { StoreProvider } from './state/store'
import type { Issue, ThreadItem } from './state/types'
import { useReport } from './useReport'

type View = { name: 'first' } | { name: 'issue'; id: string }

const RIGHTS = 'What are my rights?'

function Shell() {
  const [store, dispatch] = useStore()
  const [view, setView] = useState<View>({ name: 'first' })
  const report = useReport()

  // The sample case: a saved response for hot water at 104°F, with no building (the demo's building facts are made up).
  const openSample = async () => {
    const existing = store.issues.find((i) => i.sample)
    if (existing) return setView({ name: 'issue', id: existing.id })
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
    setView({ name: 'issue', id: issue.id })
  }

  if (view.name === 'issue') {
    const issue = store.issues.find((i) => i.id === view.id)
    if (issue) {
      const work = report.work[issue.id]
      const failed = report.failed[issue.id]
      const finding = issue.analysis?.findings[0]
      const lastNotice = issue.thread.findLastIndex((t) => t.kind === 'notice')
      const busy = Boolean(work)

      const renderItem = (t: ThreadItem, n: number) => {
        switch (t.kind) {
          case 'questions':
            return (
              <QuestionCard
                questions={t.payload.questions as Question[]}
                possible={t.payload.possible as PossibleOutcome[]}
                retake={t.payload.retake as string | null}
                known={t.payload.known as Record<string, unknown> | undefined}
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
          case 'notice':
            if (n !== lastNotice || !finding) return null
            return (
              <NoticeCard
                finding={finding}
                explaining={report.explaining[issue.id]}
                quoteFailed={report.quoteFailed[issue.id]}
                actions={
                  issue.sample ? undefined : (
                    <SuggestionChips chips={[{ label: RIGHTS, onClick: () => send(issue, RIGHTS), disabled: busy }]} />
                  )
                }
              />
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
        return names.map((name) =>
          name === 'ask'
            ? { label: 'Ask it as a question', primary: true, disabled, onClick: () => (used(), report.ask(i.id, i.note ?? '')) }
            : { label: 'Pick the problem yourself', disabled, onClick: () => (used(), report.showPicker(i.id)) },
        )
      }

      return (
        <IssueThread
          issue={issue}
          onBack={() => setView({ name: 'first' })}
          sending={busy}
          subtitle={finding?.outcome === 'violation' && finding.class ? CLASS_HEADER[finding.class] : undefined}
          onSend={(text) => send(issue, text)}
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
  return (
    <FirstVisit
      onStart={(text) => setView({ name: 'issue', id: report.start(text) })}
      onHowItWorks={() => undefined}
      onSample={openSample}
    />
  )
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
