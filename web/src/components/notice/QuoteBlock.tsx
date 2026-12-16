import type { Citation } from '../../api'
import { QUOTE_UNCHECKED } from '../../copy'

// A quote from the law, checked word for word against the cited section by the API. The check mark appears only
// next to such a quote, never under text the model wrote.
export function QuoteBlock({ citation }: { citation: Citation }) {
  return (
    <figure className="mx-4 mt-1">
      <blockquote className="border-l-[3px] border-rule py-2.5 pl-3.5 font-serif text-[15px] leading-[1.55] text-ink-2">
        “{citation.quote}”
      </blockquote>
      <figcaption className="pt-2 pb-3 text-[13px] text-stamp-dark">
        ✓ Quote checked against{' '}
        {citation.source_url ? (
          <a href={citation.source_url} target="_blank" rel="noreferrer" className="-my-3 inline-block py-3 whitespace-nowrap underline underline-offset-2">
            {citation.citation}
          </a>
        ) : (
          <span className="whitespace-nowrap">{citation.citation}</span>
        )}
      </figcaption>
    </figure>
  )
}

// /api/explain failed, so there is no checked quote to show. Said rather than left out, so the card doesn't look
// complete without one.
export function QuoteUnchecked() {
  return (
    <p role="status" className="mx-4 border-t border-[#e3e9e5] pt-3 pb-3.5 text-[13px] text-ink-soft">
      {QUOTE_UNCHECKED}
    </p>
  )
}

export function QuotesLoading() {
  return (
    <div className="mx-4 border-t border-[#e3e9e5] pt-3 pb-3.5">
      <div aria-hidden className="flex flex-col gap-2">
        <div className="h-3 w-[92%] rounded bg-[#e4eae6]" />
        <div className="h-3 w-[80%] rounded bg-[#e4eae6]" />
        <div className="h-3 w-[64%] rounded bg-[#e4eae6]" />
      </div>
      <p role="status" className="mt-2 text-[13px] text-ink-soft">
        Checking the quotes against the law text…
      </p>
    </div>
  )
}
