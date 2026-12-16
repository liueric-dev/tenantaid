import { Building2 } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { ApiError, lookupBuilding, type Building } from '../api'
import type { Home } from '../state/types'
import { Spinner } from './ui'

type State =
  | { step: 'form'; error?: 'not_found' | 'down' }
  | { step: 'looking' }
  | { step: 'found'; building: Building }

const input = 'min-h-11 rounded-lg border border-control bg-sheet px-3 text-[15px] font-normal text-ink focus:border-stamp'

// Component 9: the tenant's address, looked up in the city's records (/api/building), then "Is this your building?"
// `initial`: the address already confirmed, filled in when the tenant chooses to change it.
export function AddressCard({ initial, onConfirm, onSkip }: { initial?: Home; onConfirm: (home: Home) => void; onSkip: () => void }) {
  const [address, setAddress] = useState(initial?.address ?? '')
  const [apartment, setApartment] = useState(initial?.apartment ?? '')
  const [state, setState] = useState<State>({ step: 'form' })

  const look = async (e?: FormEvent) => {
    e?.preventDefault()
    if (!address.trim()) return
    setState({ step: 'looking' })
    try {
      setState({ step: 'found', building: await lookupBuilding(address.trim()) })
    } catch (err) {
      setState({ step: 'form', error: err instanceof ApiError && err.status === 404 ? 'not_found' : 'down' })
    }
  }

  if (state.step === 'found') {
    const b = state.building
    return (
      <div className="flex flex-col gap-3.5">
        <BuildingRecord building={b} />
        <p className="text-[15px]">Is this your building?</p>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => onConfirm({ address: address.trim(), apartment: apartment.trim(), bbl: b.bbl, building: b })}
            className="min-h-11 rounded-[22px] bg-stamp px-[18px] text-sm font-semibold text-sheet hover:bg-stamp-dark"
          >
            Yes, that's it
          </button>
          <button type="button" onClick={() => setState({ step: 'form' })} className="min-h-11 rounded-[22px] border border-control bg-sheet px-[18px] text-sm">
            No, change it
          </button>
        </div>
      </div>
    )
  }

  const looking = state.step === 'looking'
  const error = state.step === 'form' ? state.error : undefined
  return (
    <form onSubmit={look} className="flex flex-col gap-3 rounded-xl border border-rule bg-sheet p-3.5">
      <label className="flex flex-col gap-1.5 text-sm font-semibold">
        Street address
        <input value={address} onChange={(e) => setAddress(e.target.value)} autoComplete="street-address" placeholder="39-06 114th Street, Queens" className={input} />
      </label>
      <label className="flex flex-col gap-1.5 text-sm font-semibold">
        Apartment
        <input value={apartment} onChange={(e) => setApartment(e.target.value)} className={`${input} w-[120px]`} />
      </label>
      {error === 'not_found' && (
        <p role="alert" className="text-sm text-class-c-text">
          I couldn't find that address in the city's records. Check the house number: it has to match exactly, including a
          hyphen in Queens addresses.
        </p>
      )}
      {error === 'down' && (
        <div role="alert" className="flex flex-col gap-2 text-sm text-ink-2">
          <p>The city's building records aren't answering right now.</p>
          <button type="button" onClick={onSkip} className="min-h-11 self-start rounded-[22px] border border-control bg-sheet px-4 text-sm">
            Continue without building facts
          </button>
        </div>
      )}
      <button
        type="submit"
        disabled={looking || !address.trim()}
        className="flex min-h-12 items-center justify-center gap-2 rounded-[10px] bg-stamp text-[15px] font-bold text-sheet hover:bg-stamp-dark disabled:opacity-50"
      >
        {looking && <Spinner />}
        {error === 'down' ? 'Try again' : 'Look up my building'}
      </button>
    </form>
  )
}

const CLASS_BAR: Record<string, string> = { A: 'bg-class-a', B: 'bg-class-b', C: 'bg-class-c' }
const CLASS_TEXT: Record<string, string> = { A: 'text-class-a', B: 'text-class-b-text', C: 'text-class-c-text' }
const CLASS_WORD: Record<string, string> = { A: 'non-hazardous', B: 'hazardous', C: 'immediately hazardous' }

export function BuildingRecord({ building: b }: { building: Building }) {
  const v = b.open_violations
  const counts = (['A', 'B', 'C'] as const).filter((c) => (v?.by_class[c] ?? 0) > 0)
  const recent = v?.recent?.[0]
  const facts = [b.year_built && `Built ${b.year_built}`, b.units_res && `${b.units_res} apartments`, b.rent_stabilized === true && 'rent-stabilized']
  return (
    <section aria-label="Your building" className="overflow-hidden rounded-xl border border-rule bg-sheet">
      <div className="px-4 pt-3.5 pb-2.5">
        <h2 className="text-base font-[750]">{b.address}</h2>
        <p className="mt-0.5 text-[13px] text-ink-muted">{facts.filter(Boolean).join(' · ')}</p>
      </div>
      <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-3 gap-y-1.5 px-4 pb-3 text-sm">
        {b.owner && (
          <>
            <dt className="text-ink-muted">Owner</dt>
            <dd className="font-semibold">{b.owner}</dd>
          </>
        )}
        {b.hpd_registered !== undefined && (
          <>
            <dt className="text-ink-muted">Registered with HPD</dt>
            <dd className="font-semibold">{b.hpd_registered ? 'Yes' : 'No'}</dd>
          </>
        )}
      </dl>
      {v && (
        <div className="flex flex-col gap-2 border-t border-[#e3e9e5] px-4 py-3">
          <div className="flex items-baseline justify-between">
            <span className="text-sm font-bold">Open HPD violations</span>
            <span className="text-[22px] font-extrabold">{v.total}</span>
          </div>
          {v.total > 0 && (
            <div aria-hidden className="flex h-2.5 gap-0.5 overflow-hidden rounded-[5px]">
              {counts.map((c) => (
                <span key={c} className={CLASS_BAR[c]} style={{ flex: v.by_class[c] }} />
              ))}
            </div>
          )}
          <div className="flex flex-wrap gap-x-4 gap-y-1 text-[13px]">
            {counts.map((c) => (
              <span key={c}>
                <span className={`font-bold ${CLASS_TEXT[c]}`}>{v.by_class[c]}</span> {CLASS_WORD[c]} ({c})
              </span>
            ))}
          </div>
          {recent && (
            <p className="rounded-md bg-paper px-2.5 py-2 text-[13px] leading-[1.45] text-ink-soft">
              Most recent: {recent.description.toLowerCase()}
              {recent.apartment ? `, apartment ${recent.apartment}` : ''}, class {recent.class}, {recent.date}
            </p>
          )}
        </div>
      )}
      <p className="flex items-center gap-1.5 px-4 pb-3 text-xs text-[#55656e]">
        <Building2 size={13} aria-hidden /> From NYC's public building and HPD records
      </p>
    </section>
  )
}

// After the tenant confirms: the address once, with a way to change it.
export function AddressLine({ home, onChange }: { home: Home; onChange: () => void }) {
  const b = home.building
  return (
    <div className="flex items-center gap-3 rounded-xl border border-rule bg-sheet px-3.5 py-3">
      <Building2 size={20} aria-hidden className="flex-none text-stamp-dark" />
      <div className="min-w-0 flex-1">
        <div className="text-sm font-bold">
          {home.address}
          {home.apartment ? `, Apt ${home.apartment}` : ''}
        </div>
        <div className="text-[13px] text-ink-soft">
          Building found{b.units_res ? `: ${b.units_res} units` : ''}
          {b.year_built ? `, built ${b.year_built}` : ''}
        </div>
      </div>
      <button type="button" onClick={onChange} className="min-h-11 px-1 text-sm text-stamp-dark underline underline-offset-2">
        Change
      </button>
    </div>
  )
}
