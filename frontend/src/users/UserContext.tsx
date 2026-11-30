import { useQuery, useQueryClient } from '@tanstack/react-query'
import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from 'react'

import { apiFetch, type Schemas } from '../api/client'

/** The seeded demo identities (backend/db/init/001_schema.sql). */
export const DEMO_USERS = [
  { username: 'ops', label: 'ops — תפעול' },
  { username: 'banker', label: 'banker — בנקאי, צפון' },
  { username: 'manager', label: 'manager — מנהל, דרום' },
] as const

const STORAGE_KEY = 'deposit-ops.user'
const DEFAULT_USER = 'ops'

interface UserContextValue {
  user: string
  setUser: (username: string) => void
}

const UserContext = createContext<UserContextValue | null>(null)

function initialUser(): string {
  const stored = typeof localStorage !== 'undefined' ? localStorage.getItem(STORAGE_KEY) : null
  return DEMO_USERS.some((u) => u.username === stored) ? stored! : DEFAULT_USER
}

export function UserProvider({ children, initial }: { children: ReactNode; initial?: string }) {
  const queryClient = useQueryClient()
  const [user, setUserState] = useState<string>(() => initial ?? initialUser())

  const setUser = useCallback(
    (username: string) => {
      // Drop every cached response so nothing from the previous identity's scope is shown.
      queryClient.clear()
      localStorage.setItem(STORAGE_KEY, username)
      setUserState(username)
    },
    [queryClient],
  )

  const value = useMemo(() => ({ user, setUser }), [user, setUser])
  return <UserContext.Provider value={value}>{children}</UserContext.Provider>
}

export function useUser(): UserContextValue {
  const ctx = useContext(UserContext)
  if (!ctx) throw new Error('useUser must be used inside <UserProvider>')
  return ctx
}

/** Role and branch as the server sees them. */
export function useMe() {
  const { user } = useUser()
  return useQuery({
    queryKey: [user, 'me'],
    queryFn: ({ signal }) => apiFetch<Schemas['UserOut']>('/users/me', { user, signal }),
    staleTime: Infinity,
  })
}

/** True for roles that may start processing or retries (enforced again by the server). */
export function canProcess(role: string | undefined): boolean {
  return role === 'banker' || role === 'manager'
}
