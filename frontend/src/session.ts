import { useSyncExternalStore } from 'react'

export type Session = { role: 'user'; userId: string } | { role: 'admin' }

const KEY = 'recolens.session'
const listeners = new Set<() => void>()
let cached: Session | null | undefined

function read(): Session | null {
  if (cached !== undefined) return cached
  try {
    const raw = localStorage.getItem(KEY)
    const s = raw ? (JSON.parse(raw) as Session) : null
    cached = s && (s.role === 'admin' || (s.role === 'user' && typeof s.userId === 'string' && s.userId)) ? s : null
  } catch {
    cached = null
  }
  return cached
}

function write(s: Session | null) {
  cached = s
  try {
    if (s) localStorage.setItem(KEY, JSON.stringify(s))
    else localStorage.removeItem(KEY)
  } catch {
  }
  listeners.forEach((l) => l())
}

export const loginUser = (userId: string) => write({ role: 'user', userId })
export const loginAdmin = () => write({ role: 'admin' })
export const logout = () => write(null)

export function useSession(): Session | null {
  return useSyncExternalStore(
    (l) => {
      listeners.add(l)
      return () => listeners.delete(l)
    },
    read,
  )
}
