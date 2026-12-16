import { ArrowUp, Camera, WifiOff } from 'lucide-react'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import { DISCLAIMER, EMERGENCY_AFTER, EMERGENCY_BEFORE } from '../copy'
import { Spinner } from './ui'

export const MAX_MESSAGE = 500 // the API refuses a longer question or description

function useOnline(onReconnect: () => void) {
  const [online, setOnline] = useState(() => navigator.onLine)
  const reconnect = useRef(onReconnect)
  useEffect(() => {
    reconnect.current = onReconnect
  })
  useEffect(() => {
    const on = () => {
      setOnline(true)
      reconnect.current()
    }
    const off = () => setOnline(false)
    window.addEventListener('online', on)
    window.addEventListener('offline', off)
    return () => {
      window.removeEventListener('online', on)
      window.removeEventListener('offline', off)
    }
  }, [])
  return online
}

type Props = {
  label: string // read by screen readers: "Describe the problem", "Message"
  placeholder: string
  onSend: (text: string) => void
  onPhoto?: (file: File) => void
  sending?: boolean
  emergency?: boolean // the 911 line, shown where a report starts
}

// Component 3. States: idle, sending (the agent is working; nothing new can be sent), and offline (the message
// waits and goes out when the connection comes back).
export function Composer({ label, placeholder, onSend, onPhoto, sending = false, emergency = false }: Props) {
  const [text, setText] = useState('')
  const [queued, setQueued] = useState<string | null>(null)
  const online = useOnline(() => {
    if (queued !== null) {
      onSend(queued)
      setQueued(null)
    }
  })
  const file = useRef<HTMLInputElement>(null)

  const submit = (e: FormEvent) => {
    e.preventDefault()
    const t = text.trim()
    if (!t || sending || queued !== null) return
    setText('')
    if (online) onSend(t)
    else setQueued(t)
  }

  const tooLong = text.trim().length > MAX_MESSAGE

  return (
    <footer className="flex flex-col gap-2.5 px-4 pt-2 pb-4">
      {queued !== null && (
        <p role="status" className="flex items-center gap-2 self-end rounded-lg bg-amber-tint px-3 py-2 text-[13px] text-amber-text">
          <WifiOff size={15} aria-hidden />
          You're offline. Waiting to send: “{queued.length > 40 ? queued.slice(0, 40) + '…' : queued}”
        </p>
      )}
      <form
        onSubmit={submit}
        className="flex items-center gap-2 rounded-[14px] border border-control bg-sheet py-1.5 pr-1.5 pl-2 focus-within:border-stamp"
      >
        {onPhoto && (
          <>
            <button
              type="button"
              aria-label="Add a photo"
              disabled={sending}
              onClick={() => file.current?.click()}
              className="flex size-11 flex-none items-center justify-center rounded-[10px] bg-stamp-tint text-stamp-dark disabled:opacity-60"
            >
              <Camera size={20} aria-hidden />
            </button>
            <input
              ref={file}
              type="file"
              accept="image/*"
              hidden
              onChange={(e) => {
                const f = e.target.files?.[0]
                if (f) onPhoto(f)
                e.target.value = ''
              }}
            />
          </>
        )}
        <label className="flex min-w-0 flex-1">
          <span className="sr-only">{label}</span>
          <input
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder={placeholder}
            aria-invalid={tooLong || undefined}
            aria-describedby={tooLong ? 'composer-too-long' : undefined}
            className="min-w-0 flex-1 bg-transparent px-1 py-2.5 text-[15px] text-ink outline-none placeholder:text-ink-muted"
          />
        </label>
        <button
          type="submit"
          aria-label={sending ? 'Sending' : 'Send'}
          disabled={sending || tooLong || !text.trim() || queued !== null}
          className="flex size-11 flex-none items-center justify-center rounded-[10px] bg-stamp text-sheet hover:bg-stamp-dark disabled:opacity-50"
        >
          {sending ? <Spinner /> : <ArrowUp size={20} aria-hidden />}
        </button>
      </form>
      {tooLong && (
        <p id="composer-too-long" className="text-[13px] text-class-c-text">
          Keep it under {MAX_MESSAGE} characters.
        </p>
      )}
      <p className="text-center text-xs text-[#55656e]">
        {emergency && (
          <>
            {EMERGENCY_BEFORE}
            <a href="tel:911" className="-my-3 inline-block px-0.5 py-3 font-bold text-stamp-dark">
              911
            </a>
            {EMERGENCY_AFTER}
            <br />
          </>
        )}
        {DISCLAIMER}
      </p>
    </footer>
  )
}
