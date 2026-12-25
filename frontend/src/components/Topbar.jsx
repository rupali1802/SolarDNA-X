import { useState } from 'react'
import { Menu, LogOut, User } from 'lucide-react'
import { useAuth } from '../context/AuthContext'

export default function Topbar({ onMenuClick }) {
  const { user, logout } = useAuth()
  const [menuOpen, setMenuOpen] = useState(false)

  return (
    <header className="flex h-16 items-center justify-between border-b border-line bg-white px-4 lg:px-6">
      <button onClick={onMenuClick} className="rounded-md p-2 text-ink-500 hover:bg-slate-100 lg:hidden">
        <Menu size={20} />
      </button>
      <div className="hidden lg:block" />
      <div className="relative">
        <button
          onClick={() => setMenuOpen((v) => !v)}
          className="flex items-center gap-2 rounded-md px-2 py-1.5 text-sm hover:bg-slate-100"
        >
          <div className="flex h-8 w-8 items-center justify-center rounded-full bg-navy-900 text-white">
            <User size={15} />
          </div>
          <div className="hidden text-left sm:block">
            <div className="text-sm font-medium leading-tight text-ink-900">{user?.fullName}</div>
            <div className="text-xs leading-tight text-ink-500">{user?.role}</div>
          </div>
        </button>
        {menuOpen && (
          <>
            <div className="fixed inset-0 z-10" onClick={() => setMenuOpen(false)} />
            <div className="absolute right-0 top-full z-20 mt-1 w-40 rounded-md border border-line bg-white py-1 shadow-lg">
              <button
                onClick={logout}
                className="flex w-full items-center gap-2 px-3 py-2 text-sm text-ink-900 hover:bg-slate-100"
              >
                <LogOut size={14} /> Sign out
              </button>
            </div>
          </>
        )}
      </div>
    </header>
  )
}
