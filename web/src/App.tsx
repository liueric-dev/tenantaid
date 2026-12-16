import { useCallback, useState } from 'react'
import * as api from './api'
import { Message } from './components/Message'
import { Spinner } from './components/ui'
import { friendlyError } from './errors'
import { FirstVisit } from './pages/FirstVisit'
import { IssueThread } from './pages/IssueThread'
import { item, newIssue } from './state/reducer'
import { useStore } from './state/context'
import { StoreProvider } from './state/store'

type View = { name: 'first' } | { name: 'issue'; id: string }

function Shell() {
  const [store, dispatch] = useStore()
  const [view, setView] = useState<View>({ name: 'first' })
  const [busy, setBusy] = useState<string | null>(null) // the issue the agent is working on
  const [error, setError] = useState<{ issueId: string; message: string; retry?: [string, api.ChatTurn[]] } | null>(null)

  // Build step 1: every message goes to the chat. Step 2 sends a description to the report path instead.
  const reply = useCallback(
    async (issueId: string, text: string, history: api.ChatTurn[]) => {
      setBusy(issueId)
      setError(null)
      try {
        const r = await api.ask(text, null, history)
        dispatch({ type: 'post', issueId, item: item('agent', 'text', { text: r.answer, citations: r.citations }) })
      } catch (e) {
        const f = friendlyError(e)
        setError({ issueId, message: f.message, retry: f.retry ? [text, history] : undefined })
      } finally {
        setBusy(null)
      }
    },
    [dispatch],
  )

  const start = useCallback(
    (text: string) => {
      const issue = newIssue({ id: crypto.randomUUID(), note: text })
      dispatch({ type: 'add_issue', issue })
      dispatch({ type: 'post', issueId: issue.id, item: item('tenant', 'text', { text }) })
      setView({ name: 'issue', id: issue.id })
      reply(issue.id, text, [])
    },
    [dispatch, reply],
  )

  if (view.name === 'issue') {
    const issue = store.issues.find((i) => i.id === view.id)
    if (issue) {
      const history = turns(issue.thread)
      return (
        <IssueThread
          issue={issue}
          onBack={() => setView({ name: 'first' })}
          sending={busy === issue.id}
          onSend={(text) => {
            dispatch({ type: 'post', issueId: issue.id, item: item('tenant', 'text', { text }) })
            reply(issue.id, text, history)
          }}
          footer={
            busy === issue.id ? (
              <p role="status" className="flex items-center gap-2 text-[15px] text-ink-soft">
                <Spinner /> Checking…
              </p>
            ) : error?.issueId === issue.id ? (
              <div role="alert" className="flex flex-col gap-2">
                <Message role="agent" text={error.message} />
                {error.retry && (
                  <button type="button" onClick={() => error.retry && reply(issue.id, ...error.retry)} className="min-h-11 self-start font-semibold text-stamp-dark underline underline-offset-4">
                    Try again
                  </button>
                )}
              </div>
            ) : null
          }
        />
      )
    }
  }
  return <FirstVisit onStart={start} onHowItWorks={() => undefined} />
}

// The chat's earlier exchange for /api/ask: each tenant message with the agent reply after it.
function turns(thread: { role: string; kind: string; payload: Record<string, unknown> }[]): api.ChatTurn[] {
  const out: api.ChatTurn[] = []
  thread.forEach((t, n) => {
    const next = thread[n + 1]
    if (t.role === 'tenant' && t.kind === 'text' && next?.role === 'agent' && next.kind === 'text')
      out.push({ q: String(t.payload.text), a: String(next.payload.text) })
  })
  return out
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
