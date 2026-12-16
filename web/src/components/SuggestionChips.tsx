// Component 5: what the tenant can do next. At most one chip is primary (filled); the rest are outlined.
export type Chip = { label: string; onClick: () => void; primary?: boolean; disabled?: boolean }

export function SuggestionChips({ chips }: { chips: Chip[] }) {
  const firstPrimary = chips.findIndex((c) => c.primary)
  return (
    <div className="flex flex-wrap gap-2">
      {chips.map((c, n) => (
        <button
          key={c.label}
          type="button"
          onClick={c.onClick}
          disabled={c.disabled}
          className={`min-h-11 rounded-[22px] px-4 text-sm disabled:opacity-60 ${
            n === firstPrimary
              ? 'bg-stamp font-semibold text-sheet hover:bg-stamp-dark'
              : 'border border-control bg-sheet text-ink hover:border-ink'
          }`}
        >
          {c.label}
        </button>
      ))}
    </div>
  )
}
