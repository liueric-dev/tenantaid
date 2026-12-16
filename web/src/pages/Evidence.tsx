import { EvidenceList } from '../components/Evidence'
import { IssueHeader } from '../components/IssueHeader'
import { Message } from '../components/Message'
import { WaitingSteps } from '../components/WaitingSteps'
import { EVIDENCE } from '../copy'
import type { Evidence, Issue } from '../state/types'
import type { Failure, Work } from '../useReport'

type Props = {
  issue: Issue
  subtitle?: string
  onBack: () => void
  work?: Work
  failed?: Failure
  onPhoto: (file: File) => void
  onChange: (id: string, patch: Partial<Pick<Evidence, 'title' | 'entered_date'>>) => void
}

// An issue's photos kept as evidence (Evidence.dc.html), at #/issue/<id>/evidence.
export function EvidencePage({ issue, subtitle, onBack, work, failed, onPhoto, onChange }: Props) {
  return (
    <div className="flex min-h-dvh flex-col">
      <IssueHeader title={EVIDENCE.title} subtitle={subtitle} onBack={onBack} backLabel="Back to the issue" />
      <main className="flex flex-1 flex-col gap-3.5 p-4">
        <EvidenceList evidence={issue.evidence} busy={Boolean(work)} onChange={onChange} onPhoto={onPhoto} />
        <div aria-live="polite">
          {work ? (
            <WaitingSteps steps={work.steps} slow={work.slow} />
          ) : failed ? (
            <div role="alert">
              <Message role="agent" text={failed.message} />
            </div>
          ) : null}
        </div>
      </main>
    </div>
  )
}
