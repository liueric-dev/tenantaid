import { useEffect, useReducer, type ReactNode } from 'react'
import { StoreContext } from './context'
import { reducer } from './reducer'
import { browserStorage, KEY, load, parseSaved, save } from './storage'
import type { Store } from './types'

// The record is read from the browser once, and saved after every change. When another tab saves it, the two are
// merged (reducer.ts, mergeSaved), so neither tab writes over what the other added.
export function StoreProvider({ children, initial }: { children: ReactNode; initial?: Store }) {
  const value = useReducer(reducer, initial, (given) => given ?? load(browserStorage()))
  const [store, dispatch] = value
  useEffect(() => save(browserStorage(), store), [store])
  useEffect(() => {
    const onStorage = (e: StorageEvent) => {
      if (e.key !== KEY) return
      const saved = parseSaved(e.newValue)
      if (saved) dispatch({ type: 'merge_saved', saved })
    }
    window.addEventListener('storage', onStorage)
    return () => window.removeEventListener('storage', onStorage)
  }, [dispatch])
  return <StoreContext.Provider value={value}>{children}</StoreContext.Provider>
}
