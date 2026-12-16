import { describe, expect, it } from 'vitest'
import { deadlinesByClass, NO_GRACE_DETAIL, plainDeadline, shortDeadline } from './deadline'

const d = (text: string, unit: string | null = 'days') => ({ value: null, unit, text, starts: '' })

describe('plainDeadline', () => {
  it('words heat and hot water as no grace period', () => {
    const text = 'none: penalties run from day notice affixed; first violation satisfied if corrected within 24 hours and $250 paid within 10 days'
    expect(plainDeadline(d(text, 'none'))).toEqual({ headline: 'Must be fixed right away', detail: NO_GRACE_DETAIL })
  })
  it('maps the glossary deadlines', () => {
    expect(plainDeadline(d('30 days from mailing of notice'))?.headline).toBe('30 days from when HPD mails the violation notice')
    expect(plainDeadline(d('90 days from mailing of notice'))?.headline).toBe('90 days from when HPD mails the violation notice')
    expect(plainDeadline(d('21 days after service'))?.headline).toBe('21 days after HPD serves the notice')
    expect(plainDeadline(d('24 hours', 'hours'))?.headline).toBe("24 hours after HPD's notice")
  })
  it('shows nothing when no deadline is settled', () => {
    expect(plainDeadline(d('unsettled', null))).toBeNull()
    expect(plainDeadline(d('n/a', null))).toBeNull()
    expect(plainDeadline(null)).toBeNull()
  })
  it("shows any other text as the API sends it, rather than rewording it", () => {
    expect(plainDeadline(d('per HQS: 30 days'))?.headline).toBe('per HQS: 30 days')
  })
})

describe('deadlinesByClass', () => {
  it('keeps only the classes the inspector can pick', () => {
    expect(deadlinesByClass('by assigned class: A 90 days, B 30 days, C 24 hours', ['B', 'C'])).toEqual([
      { cls: 'B', time: '30 days' },
      { cls: 'C', time: '24 hours' },
    ])
  })
})

it('shortDeadline', () => {
  expect(shortDeadline('none: penalties run')).toBe('no grace period')
  expect(shortDeadline('30 days from mailing of notice')).toBe('30 days')
  expect(shortDeadline('unsettled')).toBeNull()
})
