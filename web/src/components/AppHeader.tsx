import { Logo } from './Logo'

// Component 1. Guest mode shows "How it works"; the avatar comes with accounts in Phase 3.
export function AppHeader({ onHome, onHowItWorks }: { onHome?: () => void; onHowItWorks: () => void }) {
  return (
    <header className="flex items-center justify-between px-5 py-3">
      <button type="button" onClick={onHome} className="flex min-h-11 items-center gap-2.5" aria-label="TenantAid, start">
        <Logo />
        <span className="text-[17px] font-bold tracking-[-0.01em]">TenantAid</span>
      </button>
      <button
        type="button"
        onClick={onHowItWorks}
        className="min-h-11 px-1 text-[15px] font-semibold text-stamp-dark hover:text-ink"
      >
        How it works
      </button>
    </header>
  )
}
