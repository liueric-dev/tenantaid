import { Check } from 'lucide-react'
import { Spinner } from './ui'

// Component 8: what the app is doing while it waits. After 10 seconds with a building lookup in the request, the
// slow-records note offers to go on without it, and the wait is shown on the building step.
export function WaitingSteps({ steps, slow, onSkipBuilding }: { steps: string[]; slow?: boolean; onSkipBuilding?: () => void }) {
  const active = slow ? steps.length - 1 : 0
  return (
    <div role="status" aria-live="polite" className="flex flex-col gap-3 rounded-xl border border-rule bg-sheet p-3.5">
      {steps.map((s, n) => (
        <div key={s} className={`flex items-center gap-2.5 text-[15px] ${n === active ? 'font-bold' : 'text-ink-soft'}`}>
          {n === active ? (
            <Spinner className="size-[18px] text-stamp" />
          ) : n < active ? (
            <Check size={18} aria-hidden className="text-stamp" />
          ) : (
            <span aria-hidden className="size-[18px] rounded-full border-2 border-[#b5c1ba]" />
          )}
          {slow && n === active ? `Still ${s.charAt(0).toLowerCase()}${s.slice(1)}` : s}
        </div>
      ))}
      {slow && onSkipBuilding && (
        <>
          <p className="text-sm leading-normal text-ink-soft">
            The city's records are slow right now. Your answer won't be lost; I'll show it as soon as they reply.
          </p>
          <button type="button" onClick={onSkipBuilding} className="min-h-11 self-start rounded-[22px] border border-control bg-sheet px-4 text-sm">
            Continue without building facts
          </button>
        </>
      )}
    </div>
  )
}
