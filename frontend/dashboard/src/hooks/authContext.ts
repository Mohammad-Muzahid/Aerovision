import { createContext, useContext } from 'react'

export interface Me { authenticated: boolean; username: string | null; role: 'viewer' | 'operator' | 'admin' | null; setup_required: boolean; auth: boolean }
export interface AuthState { me: Me | null; refresh: () => void }
export const AuthContext = createContext<AuthState>({ me: null, refresh: () => {} })
export const SIGNED_OUT_EVENT = 'aerovision:signed-out'

export const useAuth = () => useContext(AuthContext)

const RANK = { viewer: 0, operator: 1, admin: 2 } as const
/** True when the signed-in user has at least this role (always true when sign-in is off). */
export function useCan(role: keyof typeof RANK) {
  const { me } = useAuth()
  if (!me || !me.auth) return true
  return !!me.role && RANK[me.role] >= RANK[role]
}
