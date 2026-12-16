import { useEffect, useRef, type ReactNode } from 'react'
import { Composer } from '../components/Composer'
import { IssueHeader } from '../components/IssueHeader'
import { Message } from '../components/Message'
import type { Issue, ThreadItem } from '../state/types'

type Props = {
  issue: Issue
  onBack: () => void
  backLabel?: string
  onSend: (text: string) => void
  onPhoto?: (file: File) => void
  sending: boolean
  subtitle?: string
  renderItem?: (item: ThreadItem, index: number) => ReactNode // cards beyond plain messages
  footer?: ReactNode // what shows under the thread while the agent works, or an error
}

// One issue's thread: the tenant's messages, the agent's replies and the cards, in order.
export function IssueThread({ issue, onBack, backLabel, onSend, onPhoto, sending, subtitle, renderItem, footer }: Props) {
  const end = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    end.current?.scrollIntoView({ behavior: reduce ? 'auto' : 'smooth', block: 'end' })
  }, [issue.thread.length, footer])

  return (
    <div className="flex min-h-dvh flex-col">
      <IssueHeader title={issue.title} subtitle={subtitle} onBack={onBack} backLabel={backLabel} />
      <main aria-live="polite" className="flex flex-1 flex-col gap-3.5 p-4">
        {issue.thread.map((t, n) =>
          t.kind === 'text' ? (
            <Message key={n} role={t.role} text={String(t.payload.text ?? '')} />
          ) : (
            <div key={n}>{renderItem?.(t, n)}</div>
          ),
        )}
        {footer}
        <div ref={end} />
      </main>
      {!issue.sample && (
        <div className="sticky bottom-0 bg-paper">
          <Composer label="Message" placeholder="Ask about this issue" onSend={onSend} onPhoto={onPhoto} sending={sending} />
        </div>
      )}
    </div>
  )
}
