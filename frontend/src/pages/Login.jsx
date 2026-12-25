import { useState } from 'react'
import { useNavigate, useLocation, Navigate } from 'react-router-dom'
import { Eye, EyeOff, Zap, AlertCircle } from 'lucide-react'
import { useAuth } from '../context/AuthContext'

export default function Login() {
  const { user, login, loading, error } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [rememberMe, setRememberMe] = useState(true)

  if (user) {
    const from = location.state?.from?.pathname || '/dashboard'
    return <Navigate to={from} replace />
  }

  async function handleSubmit(e) {
    e.preventDefault()
    const ok = await login(email, password, rememberMe)
    if (ok) navigate('/dashboard', { replace: true })
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-navy-950 px-4">
      <div className="w-full max-w-sm">
        <div className="mb-8 flex flex-col items-center text-center">
          <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-lg bg-solar-500">
            <Zap size={22} className="text-navy-950" strokeWidth={2.5} />
          </div>
          <h1 className="font-mono text-lg font-semibold text-white">SolarDNA-X</h1>
          <p className="mt-1 text-sm text-ink-300">Energy DNA Lifecycle Platform</p>
        </div>

        <form onSubmit={handleSubmit} className="rounded-xl border border-navy-800 bg-navy-900 p-6 shadow-2xl">
          {error && (
            <div className="mb-4 flex items-start gap-2 rounded-md border border-crit-600/40 bg-crit-600/10 px-3 py-2.5 text-sm text-crit-500">
              <AlertCircle size={16} className="mt-0.5 flex-shrink-0" />
              <span>{error}</span>
            </div>
          )}

          <label className="mb-1.5 block text-xs font-medium uppercase tracking-wide text-ink-300">Email</label>
          <input
            type="email"
            required
            autoFocus
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@company.com"
            className="mb-4 w-full rounded-md border border-navy-700 bg-navy-800 px-3 py-2.5 text-sm text-white placeholder-ink-300/50 outline-none focus:border-solar-500"
          />

          <label className="mb-1.5 block text-xs font-medium uppercase tracking-wide text-ink-300">Password</label>
          <div className="relative mb-4">
            <input
              type={showPassword ? 'text' : 'password'}
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="w-full rounded-md border border-navy-700 bg-navy-800 px-3 py-2.5 pr-10 text-sm text-white placeholder-ink-300/50 outline-none focus:border-solar-500"
            />
            <button
              type="button"
              onClick={() => setShowPassword((v) => !v)}
              className="absolute right-3 top-1/2 -translate-y-1/2 text-ink-300 hover:text-white"
              tabIndex={-1}
            >
              {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
            </button>
          </div>

          <label className="mb-5 flex items-center gap-2 text-sm text-ink-300">
            <input
              type="checkbox"
              checked={rememberMe}
              onChange={(e) => setRememberMe(e.target.checked)}
              className="h-3.5 w-3.5 rounded border-navy-700 bg-navy-800 accent-solar-500"
            />
            Remember me
          </label>

          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-md bg-solar-500 py-2.5 text-sm font-semibold text-navy-950 transition-colors hover:bg-solar-400 disabled:opacity-60"
          >
            {loading ? 'Signing in…' : 'Login'}
          </button>
        </form>
      </div>
    </div>
  )
}
