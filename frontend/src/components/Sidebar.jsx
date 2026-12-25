import { NavLink } from 'react-router-dom'
import { LayoutDashboard, SunMedium, Dna, Wrench, Bell, Users, Zap } from 'lucide-react'
import { useAuth } from '../context/AuthContext'

const NAV_ITEMS = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/panels', label: 'Solar Panels', icon: SunMedium },
  { to: '/energy-dna', label: 'Energy DNA', icon: Dna },
  { to: '/maintenance', label: 'Maintenance', icon: Wrench },
  { to: '/alerts', label: 'Alerts', icon: Bell },
]

const ADMIN_ITEMS = [{ to: '/admin/users', label: 'Users', icon: Users }]

export default function Sidebar({ open, onClose }) {
  const { isAdmin } = useAuth()

  return (
    <>
      {open && <div className="fixed inset-0 z-30 bg-black/30 lg:hidden" onClick={onClose} />}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-64 transform bg-navy-950 transition-transform duration-200 lg:static lg:translate-x-0 ${
          open ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex h-16 items-center gap-2 border-b border-navy-800 px-5">
          <div className="flex h-8 w-8 items-center justify-center rounded-md bg-solar-500">
            <Zap size={17} className="text-navy-950" strokeWidth={2.5} />
          </div>
          <div>
            <div className="font-mono text-sm font-semibold leading-tight text-white">SolarDNA-X</div>
            <div className="text-[10px] uppercase tracking-wider text-ink-300">Lifecycle Platform</div>
          </div>
        </div>

        <nav className="flex flex-col gap-0.5 px-3 py-4">
          <p className="px-3 pb-1.5 text-[10px] font-semibold uppercase tracking-wider text-ink-300">Monitor</p>
          {NAV_ITEMS.map((item) => (
            <SidebarLink key={item.to} {...item} onClick={onClose} />
          ))}

          {isAdmin && (
            <>
              <p className="mt-5 px-3 pb-1.5 text-[10px] font-semibold uppercase tracking-wider text-ink-300">Admin</p>
              {ADMIN_ITEMS.map((item) => (
                <SidebarLink key={item.to} {...item} onClick={onClose} />
              ))}
            </>
          )}
        </nav>
      </aside>
    </>
  )
}

function SidebarLink({ to, label, icon: Icon, onClick }) {
  return (
    <NavLink
      to={to}
      onClick={onClick}
      className={({ isActive }) =>
        `relative flex items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors ${
          isActive ? 'bg-navy-800 text-white' : 'text-ink-300 hover:bg-navy-900 hover:text-white'
        }`
      }
    >
      {({ isActive }) => (
        <>
          {isActive && <span className="absolute left-0 top-1/2 h-4 w-0.5 -translate-y-1/2 rounded-r bg-solar-500" />}
          <Icon size={16} strokeWidth={2} />
          {label}
        </>
      )}
    </NavLink>
  )
}
