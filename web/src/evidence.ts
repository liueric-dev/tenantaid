// What the Evidence screen says about each photo (build-spec component 10, Evidence.dc.html). Pure, so it can be tested.
import { EVIDENCE } from './copy'
import type { Evidence } from './state/types'

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

// "Dec 15, 7:42 p.m." from the photo's own clock ("2026-12-15T19:42:00-05:00"). The time is shown as the phone
// wrote it, never moved to the browser's time zone. The year shows only when it isn't this year.
export function takenWhen(takenAt: string, thisYear = new Date().getFullYear()): string | null {
  const m = takenAt.match(/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/)
  if (!m) return null
  const [year, month, day, hour, minute] = m.slice(1).map(Number)
  const h = hour % 12 || 12
  const date = `${MONTHS[month - 1]} ${day}${year !== thisYear ? `, ${year}` : ''}`
  return `${date}, ${h}:${String(minute).padStart(2, '0')} ${hour < 12 ? 'a.m.' : 'p.m.'}`
}

// The line under the date: where the photo was taken, and the camera. Null when the photo says neither.
export function placeLine(e: Pick<Evidence, 'location_match' | 'camera'>): { text: string; match: boolean | null } | null {
  const place = e.location_match === true ? EVIDENCE.matches : e.location_match === false ? EVIDENCE.doesNotMatch : null
  const text = [place, e.camera].filter(Boolean).join(' · ')
  return text ? { text, match: e.location_match } : null
}

export const photosAdded = (n: number) => (n === 1 ? '1 photo added to this issue' : `${n} photos added to this issue`)
