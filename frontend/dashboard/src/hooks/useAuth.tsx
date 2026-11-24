import { useCallback, useEffect, useState } from 'react'
import { api } from '../api/client'
import { AuthContext, SIGNED_OUT_EVENT, type Me } from './authContext'

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [me, setMe] = useState<Me | null>(null)
  const refresh = useCallback(() => {
    api.me().then(({ data }) => setMe(data)).catch(() => setMe(null))
  }, [])
  useEffect(() => {
    refresh()
    window.addEventListener(SIGNED_OUT_EVENT, refresh)
    return () => window.removeEventListener(SIGNED_OUT_EVENT, refresh)
  }, [refresh])
  return <AuthContext.Provider value={{ me, refresh }}>{children}</AuthContext.Provider>
}
