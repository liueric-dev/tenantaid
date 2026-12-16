import { AppHeader } from '../components/AppHeader'
import { Composer } from '../components/Composer'
import { FIRST_VISIT, STARTERS } from '../copy'

type Props = {
  onStart: (text: string) => void
  onPhoto: (file: File) => void
  onHowItWorks: () => void
  onSample?: () => void
}

// The first visit lands in the chat (decisions.md): mockups/Main.dc.html.
export function FirstVisit({ onStart, onPhoto, onHowItWorks, onSample }: Props) {
  return (
    <div className="flex min-h-dvh flex-col">
      <AppHeader onHowItWorks={onHowItWorks} />
      <main className="flex flex-1 flex-col gap-6 px-5 pt-7">
        <div>
          <h1 className="text-[34px] leading-[1.08] font-extrabold tracking-[-0.025em]">{FIRST_VISIT.title}</h1>
          <p className="mt-3.5 text-base leading-normal text-ink-muted">{FIRST_VISIT.lede}</p>
        </div>
        <ul className="flex flex-col gap-2">
          {STARTERS.map((s) => (
            <li key={s}>
              <button
                type="button"
                onClick={() => onStart(s)}
                className="min-h-12 w-full rounded-[10px] border border-rule bg-sheet px-4 py-3 text-left text-[15px] hover:border-control"
              >
                {s}
              </button>
            </li>
          ))}
        </ul>
        {onSample && (
          <button
            type="button"
            onClick={onSample}
            className="flex items-center gap-3.5 rounded-[10px] bg-stamp-tint px-4 py-3.5 text-left"
          >
            <span
              aria-hidden
              className="flex size-10 flex-none items-center justify-center rounded-md bg-class-c text-[22px] font-extrabold text-sheet"
            >
              C
            </span>
            <span className="flex flex-col gap-0.5">
              <span className="text-[15px] font-semibold">{FIRST_VISIT.sampleTitle}</span>
              <span className="text-[13px] text-ink-soft">{FIRST_VISIT.sampleLine}</span>
            </span>
          </button>
        )}
      </main>
      <Composer label="Describe the problem" placeholder={FIRST_VISIT.placeholder} onSend={onStart} onPhoto={onPhoto} emergency />
    </div>
  )
}
