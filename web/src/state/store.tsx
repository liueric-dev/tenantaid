import { useEffect, useReducer, type ReactNode } from 'react'
import { StoreContext } from './context'
import { reducer } from './reducer'
import { browserStorage, load, save } from './storage'
import type { Store } from './types'

// The record is read from the browser once, and saved after every change.
export function StoreProvider({ children, initial }: { children: ReactNode; initial?: Store }) {
  const value = useReducer(reducer, initial, (given) => given ?? load(browserStorage()))
  const [store] = value
  useEffect(() => save(browserStorage(), store), [store])
  return <StoreContext.Provider value={value}>{children}</StoreContext.Provider>
}
