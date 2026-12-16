import { useEffect, useState } from 'react'

// Placeholder until build step 1 (docs/frontend/build-spec.md, section 6). It only shows whether the API is up.
export default function App() {
  const [api, setApi] = useState<'checking' | 'up' | 'down'>('checking')

  useEffect(() => {
    fetch('/api/health')
      .then((r) => setApi(r.ok ? 'up' : 'down'))
      .catch(() => setApi('down'))
  }, [])

  return (
    <main className="mx-auto max-w-xl px-4 py-12">
      <h1 className="text-[34px] font-extrabold leading-tight">TenantAid</h1>
      <p className="mt-3 text-ink-soft">
        The frontend starts here. API:{' '}
        <span className={api === 'up' ? 'text-stamp-dark font-semibold' : 'text-class-c-text font-semibold'}>
          {api === 'checking' ? 'checking…' : api === 'up' ? 'running' : 'not reachable (run make demo-api)'}
        </span>
      </p>
    </main>
  )
}
