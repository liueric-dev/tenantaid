import { ChevronLeft } from 'lucide-react'

// Component 2: back, the issue's title, and a subtitle such as "Most serious (class C) · Apt 4B".
// `backLabel`: where back goes, "Back to your issues" once there is a list.
export function IssueHeader({
  title,
  subtitle,
  onBack,
  backLabel = 'Back',
}: {
  title: string
  subtitle?: string
  onBack: () => void
  backLabel?: string
}) {
  return (
    <header className="flex items-center gap-2 border-b border-rule-soft px-3 py-2.5">
      <button type="button" onClick={onBack} aria-label={backLabel} className="flex size-11 items-center justify-center">
        <ChevronLeft size={24} aria-hidden />
      </button>
      <div className="min-w-0">
        <h1 className="truncate text-base font-bold">{title}</h1>
        {subtitle && <p className="truncate text-[13px] text-ink-soft">{subtitle}</p>}
      </div>
    </header>
  )
}
