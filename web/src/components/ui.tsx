import { AlertTriangle, Check, Copy } from 'lucide-react'
import { useState, type ButtonHTMLAttributes, type ReactNode } from 'react'
import { ApiError } from '../api'

type Variant = 'primary' | 'secondary' | 'quiet'

export function Button({
  variant = 'primary',
  className = '',
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant }) {
  const styles: Record<Variant, string> = {
    primary: 'bg-stamp text-sheet hover:bg-stamp-dark disabled:bg-ink-soft/40',
    secondary: 'bg-sheet text-ink border border-ink/25 hover:border-ink/60 disabled:text-ink-soft/60',
    quiet: 'text-stamp-dark underline underline-offset-4 decoration-stamp/40 hover:decoration-stamp px-0',
  }
  return (
    <button
      className={`inline-flex items-center justify-center gap-2 rounded-md px-4 py-2.5 text-[0.95rem] font-semibold transition-colors disabled:cursor-not-allowed ${styles[variant]} ${className}`}
      {...props}
    />
  )
}

// `className` replaces the default look. "Copied" is read out where the button sits in an aria-live region.
export function CopyButton({ text, label = 'Copy', className }: { text: string; label?: string; className?: string }) {
  const [done, setDone] = useState(false)
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text)
      setDone(true)
      setTimeout(() => setDone(false), 1800)
    } catch {
      /* the browser refused the clipboard; the text is on screen to select */
    }
  }
  const content = (
    <>
      {done ? <Check size={15} aria-hidden /> : <Copy size={15} aria-hidden />}
      {done ? 'Copied' : label}
    </>
  )
  if (className)
    return (
      <button type="button" className={className} onClick={copy}>
        {content}
      </button>
    )
  return (
    <Button variant="secondary" className="px-3 py-1.5 text-sm" onClick={copy}>
      {content}
    </Button>
  )
}

export function ErrorNote({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  if (!error) return null
  const message = error instanceof Error ? error.message : String(error)
  const status = error instanceof ApiError ? error.status : 0
  const canRetry = onRetry && status !== 429 && status !== 413 && !(error instanceof ApiError && error.retryAfter)
  return (
    <div role="alert" className="flex items-start gap-3 rounded-md border border-class-c/40 bg-class-c-tint px-4 py-3 text-[0.95rem]">
      <AlertTriangle size={18} className="mt-0.5 shrink-0 text-class-c" aria-hidden />
      <div className="flex-1">
        <p>{message}</p>
        {canRetry && (
          <button className="mt-1 font-semibold text-class-c underline underline-offset-4" onClick={onRetry}>
            Try again
          </button>
        )}
      </div>
    </div>
  )
}

export function Spinner({ className = '' }: { className?: string }) {
  return (
    <span
      aria-hidden
      className={`inline-block size-4 animate-spin rounded-full border-2 border-current border-r-transparent motion-reduce:animate-none ${className}`}
    />
  )
}

export function Field({ label, hint, children }: { label: string; hint?: ReactNode; children: ReactNode }) {
  return (
    <label className="block">
      <span className="block text-[0.95rem] font-semibold">{label}</span>
      {hint && <span className="mt-0.5 block text-sm text-ink-soft">{hint}</span>}
      <span className="mt-1.5 block">{children}</span>
    </label>
  )
}

export const inputClass =
  'w-full rounded-md border border-ink/25 bg-sheet px-3 py-2.5 text-base placeholder:text-ink-soft/60 focus:border-stamp focus:outline-none focus-visible:outline-3 focus-visible:outline-stamp/50'

export function downloadText(name: string, text: string, type = 'text/plain') {
  const url = URL.createObjectURL(new Blob([text], { type }))
  const a = document.createElement('a')
  a.href = url
  a.download = name
  a.click()
  URL.revokeObjectURL(url)
}
