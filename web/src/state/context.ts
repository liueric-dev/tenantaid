import { createContext, useContext, type Dispatch } from 'react'
import type { Action } from './reducer'
import type { Store } from './types'

export const StoreContext = createContext<[Store, Dispatch<Action>] | null>(null)

export function useStore() {
  const ctx = useContext(StoreContext)
  if (!ctx) throw new Error('useStore outside StoreProvider')
  return ctx
}
