import { PICK_ORDER, PROBLEM_TITLES } from '../copy'

// "Pick the problem yourself": the eight problems the app checks. Picking one makes no model call.
export function PickProblem({ onPick, picked, disabled }: { onPick: (type: string) => void; picked?: string; disabled?: boolean }) {
  return (
    <div className="grid grid-cols-2 gap-2">
      {PICK_ORDER.map((t) => {
        const on = picked === t
        return (
          <button
            key={t}
            type="button"
            aria-pressed={on}
            disabled={disabled || Boolean(picked)}
            onClick={() => onPick(t)}
            className={`min-h-11 rounded-lg px-3 py-2 text-left text-sm ${
              on ? 'border-2 border-stamp bg-stamp-tint font-bold text-stamp-dark' : 'border border-control bg-sheet hover:border-ink disabled:opacity-60'
            }`}
          >
            {PROBLEM_TITLES[t]}
          </button>
        )
      })}
    </div>
  )
}
