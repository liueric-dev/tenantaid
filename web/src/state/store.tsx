import { useReducer, type ReactNode } from 'react'
import { StoreContext } from './context'
import { emptyStore, reducer } from './reducer'
import type { Store } from './types'

export function StoreProvider({ children, initial = emptyStore }: { children: ReactNode; initial?: Store }) {
  const value = useReducer(reducer, initial)
  return <StoreContext.Provider value={value}>{children}</StoreContext.Provider>
}
