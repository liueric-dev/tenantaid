// The guest's record in localStorage: one versioned entry (build-spec section 4). Only listed issues are kept: an
// issue whose problem the tenant never confirmed, and the sample case, are dropped.
import { isListed } from '../issues'
import { emptyStore, inOrder } from './reducer'
import type { Store } from './types'

export const KEY = 'tenantaid'

export const toSaved = (store: Store): Store => ({ ...store, issues: inOrder(store.issues.filter(isListed)) })

const isRecord = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v)

function isStore(v: unknown): v is Store {
  return (
    isRecord(v) &&
    v.version === 1 &&
    (v.home === null || isRecord(v.home)) &&
    Array.isArray(v.issues) &&
    v.issues.every((i) => isRecord(i) && typeof i.id === 'string' && Array.isArray(i.thread) && isRecord(i.answers))
  )
}

// The saved text as a record, or null when it can't be read (bad JSON, another version, the wrong shape).
export function parseSaved(raw: string | null | undefined): Store | null {
  if (!raw) return null
  try {
    const data: unknown = JSON.parse(raw)
    return isStore(data) ? toSaved(data) : null
  } catch {
    return null
  }
}

// A record that can't be read starts the guest over.
export function load(storage: Pick<Storage, 'getItem'> | null): Store {
  try {
    return parseSaved(storage?.getItem(KEY)) ?? emptyStore
  } catch {
    return emptyStore // a browser that refuses access to storage
  }
}

// A full or blocked store (private browsing) leaves the session working in memory.
export function save(storage: Pick<Storage, 'setItem'> | null, store: Store) {
  try {
    storage?.setItem(KEY, JSON.stringify(toSaved(store)))
  } catch {
    // nothing to do: the record stays in memory for this visit
  }
}

export function browserStorage(): Storage | null {
  try {
    return window.localStorage
  } catch {
    return null
  }
}
