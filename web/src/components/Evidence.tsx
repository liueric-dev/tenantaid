// Photos as evidence (build-spec components 10 and 11; Evidence.dc.html, Errors.dc.html, CaseThread.dc.html).
import { Camera, Check, ImagePlus, MapPinOff } from 'lucide-react'
import { evidenceThumbUrl, evidenceUrl, type PhotoQuality } from '../api'
import { EVIDENCE, PHOTO_QUALITY } from '../copy'
import { photosAdded, placeLine, takenWhen } from '../evidence'
import type { Evidence } from '../state/types'
import { usePhotoInput } from './PhotoInput'

const pill = 'inline-flex min-h-11 items-center gap-2 self-start rounded-[22px] border border-control bg-sheet px-4 text-sm text-ink hover:border-ink disabled:opacity-60'

// The tenant's photo in the thread, on the right like their messages.
export function PhotoBubble({ evidenceId }: { evidenceId: string }) {
  return (
    <div className="flex justify-end">
      <a href={evidenceUrl(evidenceId)} target="_blank" rel="noreferrer" aria-label={`${EVIDENCE.yourPhoto}: ${EVIDENCE.openFull}`}>
        <img
          src={evidenceThumbUrl(evidenceId)}
          alt=""
          className="max-h-[220px] max-w-[220px] rounded-[14px_14px_4px_14px] border border-rule bg-user-bubble object-cover"
        />
      </a>
    </div>
  )
}

// "Saved as evidence.", with the way to the Evidence screen on the latest one.
export function EvidenceSaved({ count, onSee }: { count: number; onSee?: () => void }) {
  return (
    <div className="flex flex-col gap-2">
      <p className="flex items-center gap-2 text-[15px]">
        <Check size={18} aria-hidden className="text-stamp" />
        {EVIDENCE.saved}
      </p>
      {onSee && (
        <button type="button" onClick={onSee} className={pill}>
          {EVIDENCE.see(count)}
        </button>
      )}
    </div>
  )
}

// Component 11: the photo was good enough to check, but weak for the tenant's records.
export function PhotoQualityNote({
  quality,
  added,
  busy,
  onPhoto,
  onSee,
}: {
  quality: PhotoQuality
  added: boolean // a photo was added after this one
  busy: boolean
  onPhoto: (file: File) => void
  onSee: () => void
}) {
  const picker = usePhotoInput(onPhoto)
  return (
    <section aria-label={PHOTO_QUALITY.title} className="flex flex-col gap-2.5 rounded-xl border border-amber-border bg-amber-tint p-3.5 text-amber-text">
      <h3 className="text-[15px] font-bold">{PHOTO_QUALITY.title}</h3>
      <ul className="flex list-disc flex-col gap-1 pl-5 text-sm leading-normal">
        {quality.retake_requests.map((r) => (
          <li key={r}>{r}</li>
        ))}
      </ul>
      {added ? (
        <>
          <p className="text-sm">{PHOTO_QUALITY.added}</p>
          <button type="button" onClick={onSee} className={pill}>
            {EVIDENCE.seeAll}
          </button>
        </>
      ) : (
        <button type="button" onClick={picker.open} disabled={busy} className={pill}>
          <ImagePlus size={17} aria-hidden /> {PHOTO_QUALITY.better}
        </button>
      )}
      {picker.input}
      <p className="text-[13px]">{PHOTO_QUALITY.keepOriginal}</p>
    </section>
  )
}

// One photo on the Evidence screen (component 10).
function EvidenceItem({ e, onChange }: { e: Evidence; onChange: (patch: Partial<Pick<Evidence, 'title' | 'entered_date'>>) => void }) {
  const when = e.taken_at ? takenWhen(e.taken_at) : null
  const place = placeLine(e)
  return (
    <li className="flex gap-3 rounded-xl border border-rule bg-sheet p-3">
      <a href={evidenceUrl(e.id)} target="_blank" rel="noreferrer" aria-label={`${EVIDENCE.openFull}: ${e.title}`} className="flex-none">
        <img src={evidenceThumbUrl(e.id)} alt="" className="size-[72px] rounded-lg border border-rule-soft bg-paper object-cover" />
      </a>
      <div className="flex min-w-0 flex-1 flex-col gap-1">
        <label className="flex flex-col">
          <span className="sr-only">{EVIDENCE.titleLabel}</span>
          <input
            value={e.title}
            onChange={(ev) => onChange({ title: ev.target.value })}
            maxLength={80}
            className="min-h-11 rounded-md border border-transparent bg-transparent px-1 -mx-1 text-[15px] font-bold text-ink hover:border-rule focus:border-stamp focus:outline-none"
          />
        </label>
        {when ? (
          <p className="text-[13px] text-ink-soft">Taken {when}</p>
        ) : (
          <>
            <p className="text-[13px] text-ink-soft">{EVIDENCE.noDate}</p>
            <label className="flex flex-col gap-1 text-[13px] font-semibold text-ink-2">
              {EVIDENCE.enterDate}
              <input
                type="date"
                value={e.entered_date ?? ''}
                onChange={(ev) => onChange({ entered_date: ev.target.value || null })}
                className="min-h-11 max-w-[220px] rounded-md border border-control bg-sheet px-2 text-[15px] font-normal text-ink focus:border-stamp focus:outline-none"
              />
            </label>
          </>
        )}
        {place && (
          <p className={`flex items-start gap-1.5 text-[13px] ${place.match ? 'text-stamp-dark' : 'text-ink-soft'}`}>
            {place.match === true && <Check size={15} aria-hidden className="mt-px flex-none" />}
            {place.match === false && <MapPinOff size={15} aria-hidden className="mt-px flex-none" />}
            <span>{place.text}</span>
          </p>
        )}
      </div>
    </li>
  )
}

export function EvidenceList({
  evidence,
  busy,
  onChange,
  onPhoto,
}: {
  evidence: Evidence[]
  busy: boolean
  onChange: (id: string, patch: Partial<Pick<Evidence, 'title' | 'entered_date'>>) => void
  onPhoto: (file: File) => void
}) {
  const camera = usePhotoInput(onPhoto, true)
  const library = usePhotoInput(onPhoto)
  return (
    <div className="flex flex-col gap-3.5">
      {evidence.length > 0 ? (
        <p className="flex items-center gap-2 self-start rounded-lg bg-stamp-tint px-3 py-2 text-sm font-semibold text-stamp-dark">
          <Check size={18} aria-hidden /> {photosAdded(evidence.length)}
        </p>
      ) : (
        <p className="text-[15px]">{EVIDENCE.none}</p>
      )}
      <p className="text-sm leading-normal text-ink-soft">{EVIDENCE.privacy}</p>
      {evidence.length > 0 && (
        <ul className="flex flex-col gap-2.5">
          {evidence.map((e) => (
            <EvidenceItem key={e.id} e={e} onChange={(patch) => onChange(e.id, patch)} />
          ))}
        </ul>
      )}
      <div className="grid grid-cols-2 gap-2">
        <button
          type="button"
          onClick={camera.open}
          disabled={busy}
          className="flex min-h-12 items-center justify-center gap-2 rounded-[10px] bg-stamp px-3 text-[15px] font-semibold text-sheet hover:bg-stamp-dark disabled:opacity-60"
        >
          <Camera size={18} aria-hidden /> {EVIDENCE.takePhoto}
        </button>
        <button
          type="button"
          onClick={library.open}
          disabled={busy}
          className="flex min-h-12 items-center justify-center gap-2 rounded-[10px] border border-control bg-sheet px-3 text-[15px] font-semibold text-ink hover:border-ink disabled:opacity-60"
        >
          <ImagePlus size={18} aria-hidden /> {EVIDENCE.library}
        </button>
      </div>
      {camera.input}
      {library.input}
      <p className="text-[13px] text-ink-muted">{EVIDENCE.keepOriginals}</p>
    </div>
  )
}
