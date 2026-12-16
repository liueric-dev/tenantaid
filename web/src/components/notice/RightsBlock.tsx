import { LEGAL_HELP } from '../../copy'

// What the tenant is entitled to (the row's written explanation), then where to get free legal help.
export function RightsBlock({ rights }: { rights?: string }) {
  return (
    <div className="mx-4 flex flex-col gap-2 border-t border-[#e3e9e5] py-3 text-sm leading-[1.45]">
      {rights && (
        <>
          <h3 className="text-[13px] font-bold text-ink-muted">Your rights</h3>
          <p className="text-ink-2">{rights}</p>
        </>
      )}
      <p className="text-ink-soft">{LEGAL_HELP}</p>
    </div>
  )
}
