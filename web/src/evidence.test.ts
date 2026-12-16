import { describe, expect, it } from 'vitest'
import type { EvidenceCopy } from './api'
import { photosAdded, placeLine, takenWhen } from './evidence'
import { mergeSaved, newIssue, reducer, item } from './state/reducer'
import type { Store } from './state/types'

describe('the Evidence screen’s lines', () => {
  it('shows the time the phone wrote, never moved to another time zone', () => {
    expect(takenWhen('2026-12-15T19:42:00-05:00', 2026)).toBe('Dec 15, 7:42 p.m.')
    expect(takenWhen('2026-12-13T08:05:00', 2026)).toBe('Dec 13, 8:05 a.m.')
    expect(takenWhen('2026-12-13T00:30:00+09:00', 2026)).toBe('Dec 13, 12:30 a.m.')
    expect(takenWhen('2026-07-04T12:00:00', 2026)).toBe('Jul 4, 12:00 p.m.')
    expect(takenWhen('2025-12-13T08:05:00', 2026)).toBe('Dec 13, 2025, 8:05 a.m.')
    expect(takenWhen('yesterday', 2026)).toBeNull()
  })

  it('says where the photo was taken only when the photo and the address say so', () => {
    expect(placeLine({ location_match: true, camera: 'Apple iPhone 15' })).toEqual({
      text: "Photo's location matches your address · Apple iPhone 15",
      match: true,
    })
    expect(placeLine({ location_match: false, camera: null })?.text).toBe("Photo's location doesn't match your address")
    expect(placeLine({ location_match: null, camera: 'Pixel 8' })).toEqual({ text: 'Pixel 8', match: null })
    expect(placeLine({ location_match: null, camera: null })).toBeNull() // a screenshot: nothing to say
  })

  it('counts the photos', () => {
    expect(photosAdded(1)).toBe('1 photo added to this issue')
    expect(photosAdded(2)).toBe('2 photos added to this issue')
  })
})

describe('evidence in the browser’s record', () => {
  const copy = (id: string): EvidenceCopy => ({
    id,
    url: `/api/evidence/${id}`,
    thumb_url: `/api/evidence/${id}/thumb`,
    taken_at: null,
    camera: null,
    location_match: null,
  })
  const store = (): Store => ({ version: 1, home: null, issues: [newIssue({ id: 'i', problem_type: 'mold' })] })

  it('titles photos in the order they were added, once each, and keeps the tenant’s edits', () => {
    let s = reducer(store(), { type: 'add_evidence', issueId: 'i', copy: copy('evidence-a') })
    s = reducer(s, { type: 'add_evidence', issueId: 'i', copy: copy('evidence-b') })
    s = reducer(s, { type: 'add_evidence', issueId: 'i', copy: copy('evidence-a') })
    expect(s.issues[0].evidence.map((e) => [e.id, e.title])).toEqual([
      ['evidence-a', 'Photo 1'],
      ['evidence-b', 'Photo 2'],
    ])
    s = reducer(s, { type: 'patch_evidence', issueId: 'i', evidenceId: 'evidence-b', patch: { title: 'Text to the super', entered_date: '2026-12-14' } })
    expect(s.issues[0].evidence[1]).toMatchObject({ title: 'Text to the super', entered_date: '2026-12-14' })
  })

  it('keeps a photo added in another tab: adding one grows the thread', () => {
    const mine = store()
    let theirs = reducer(mine, { type: 'add_evidence', issueId: 'i', copy: copy('evidence-a') })
    theirs = reducer(theirs, { type: 'post', issueId: 'i', item: item('tenant', 'photo', { evidence_id: 'evidence-a' }) })
    expect(mergeSaved(mine, theirs).issues[0].evidence.map((e) => e.id)).toEqual(['evidence-a'])
    expect(mergeSaved(theirs, mine).issues[0].evidence.map((e) => e.id)).toEqual(['evidence-a'])
  })
})
