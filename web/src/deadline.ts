// The deadline in plain words, from the copy glossary (build-spec section 5). Only the API texts below are reworded;
// any other text is shown as the API sends it, rather than worded from memory.
import type { Finding } from './api'

export const NO_GRACE_DETAIL =
  'The law gives no grace period. Once HPD posts a violation notice, fines can run every day. For a first violation, the landlord clears them by fixing it within 24 hours and paying $250.'

const EXACT: Record<string, string> = {
  '90 days from mailing of notice': '90 days from when HPD mails the violation notice',
  '30 days from mailing of notice': '30 days from when HPD mails the violation notice',
  '21 days after service': '21 days after HPD serves the notice',
  '24 hours': "24 hours after HPD's notice",
}

export type PlainDeadline = { headline: string; detail?: string }

export function plainDeadline(deadline: Finding['deadline']): PlainDeadline | null {
  if (!deadline?.text) return null
  const text = deadline.text.trim()
  if (deadline.unit === 'none' || text.startsWith('none:')) return { headline: 'Must be fixed right away', detail: NO_GRACE_DETAIL }
  if (EXACT[text]) return { headline: EXACT[text] }
  if (text === 'n/a' || text === 'unsettled' || text.startsWith('by assigned class')) return null
  return { headline: text }
}

// "by assigned class: A 90 days, B 30 days, C 24 hours", for the classes HPD's inspector can pick.
export function deadlinesByClass(text: string | undefined, classes: string[]): { cls: string; time: string }[] {
  if (!text?.startsWith('by assigned class')) return []
  const found = [...text.matchAll(/\b([ABC]) (\d+ (?:days|hours))/g)].map((m) => ({ cls: m[1], time: m[2] }))
  return found.filter((d) => classes.includes(d.cls))
}

// A short form for "It could be: …" lines.
export function shortDeadline(text: string | null | undefined): string | null {
  if (!text) return null
  if (text.startsWith('none:')) return 'no grace period'
  const m = text.match(/^(\d+ (?:days|hours))/)
  return m ? m[1] : null
}
