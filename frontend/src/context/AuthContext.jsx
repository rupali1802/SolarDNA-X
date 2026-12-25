import { createContext, useContext, useState, useCallback } from 'react'
import authService from '../services/authService'
import { STORAGE_KEY } from '../services/api'

const AuthContext = createContext(null)

function loadStoredUser() {
  const raw = localStorage.getItem(STORAGE_KEY) || sessionStorage.getItem(STORAGE_KEY)
  return raw ? JSON.parse(raw) : null
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(loadStoredUser)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const login = useCallback(async (email, password, rememberMe) => {
    setLoading(true)
    setError(null)
    try {
      const data = await authService.login(email, password)
      const userData = { token: data.access_token, role: data.role, fullName: data.full_name, userId: data.user_id }
      setUser(userData)
      const storage = rememberMe ? localStorage : sessionStorage
      storage.setItem(STORAGE_KEY, JSON.stringify(userData))
      return true
    } catch (err) {
      const message = !err.response
        ? 'Cannot reach the server -- check your connection and that the backend is running.'
        : err.response.status === 401
        ? 'Invalid email or password.'
        : err.response.status === 403
        ? 'This account has been deactivated.'
        : 'Something went wrong. Please try again.'
      setError(message)
      return false
    } finally {
      setLoading(false)
    }
  }, [])

  const logout = useCallback(() => {
    setUser(null)
    localStorage.removeItem(STORAGE_KEY)
    sessionStorage.removeItem(STORAGE_KEY)
  }, [])

  return (
    <AuthContext.Provider value={{ user, login, logout, loading, error, isAdmin: user?.role === 'ADMIN' }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used within an AuthProvider')
  return ctx
}
