import { expect, it } from 'vitest'
import { hashOf, parseHash } from './route'

it('reads the open screen from the hash and writes it back', () => {
  for (const view of [{ name: 'home' }, { name: 'issue', id: '0b6c1d2e-3f40-4a5b-8c7d-9e0f1a2b3c4d' }, { name: 'evidence', id: '0b6c1d2e' }, { name: 'letter', id: '0b6c1d2e' }, { name: 'first' }] as const)
    expect(parseHash(hashOf(view))).toEqual(view)
})

it('opens the first visit for a hash it does not know', () => {
  for (const hash of ['', '#', '#/issue/', '#/issue/a b', '#/other', '#/issues/x', '#/issue/x/evidence/y', '#/issue//evidence', '#/issue/x/letters', '#/issue/x/letter/y']) expect(parseHash(hash)).toEqual({ name: 'first' })
})
