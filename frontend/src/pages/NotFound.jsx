import { Link } from 'react-router-dom'
import { Zap } from 'lucide-react'

export default function NotFound() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-slate-50 px-4 text-center">
      <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-lg bg-navy-900">
        <Zap size={22} className="text-solar-500" />
      </div>
      <h1 className="text-2xl font-semibold text-ink-900">404</h1>
      <p className="mt-1 text-sm text-ink-500">This page doesn't exist.</p>
      <Link to="/dashboard" className="mt-5 rounded-md bg-navy-900 px-4 py-2 text-sm font-medium text-white hover:bg-navy-800">
        Back to Dashboard
      </Link>
    </div>
  )
}
