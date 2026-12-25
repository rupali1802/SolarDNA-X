import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Search, SunMedium, ChevronUp, ChevronDown, QrCode } from 'lucide-react'
import panelService from '../services/panelService'
import DataSourceBadge from '../components/DataSourceBadge'
import { SkeletonTable } from '../components/LoadingSkeleton'
import EmptyState from '../components/EmptyState'
import { useAuth } from '../context/AuthContext'

const STATUS_STYLES = {
  ACTIVE: 'bg-good-500/10 text-good-600',
  INACTIVE: 'bg-slate-200 text-ink-500',
  MAINTENANCE: 'bg-warn-500/10 text-warn-600',
  DECOMMISSIONED: 'bg-crit-500/10 text-crit-600',
}

const HEALTH_STYLES = {
  Excellent: 'text-good-600', Good: 'text-good-600', Warning: 'text-warn-600', Critical: 'text-crit-600',
}

export default function Panels() {
  const { isAdmin } = useAuth()
  const navigate = useNavigate()
  const [items, setItems] = useState([])
  const [total, setTotal] = useState(0)
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [sortBy, setSortBy] = useState('created_at')
  const [sortDir, setSortDir] = useState('desc')
  const [page, setPage] = useState(1)
  const pageSize = 10
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    let cancelled = false
    async function load() {
      setLoading(true)
      setError(null)
      try {
        const data = await panelService.list({
          search: search || undefined,
          status: statusFilter || undefined,
          sort_by: sortBy, sort_dir: sortDir, page, page_size: pageSize,
        })
        if (!cancelled) { setItems(data.items); setTotal(data.total) }
      } catch (err) {
        if (!cancelled) setError(err.response?.data?.detail || 'Could not load panels.')
      } finally {
        if (!cancelled) setLoading(false)
      }
    }
    const t = setTimeout(load, 250) // debounce search typing
    return () => { cancelled = true; clearTimeout(t) }
  }, [search, statusFilter, sortBy, sortDir, page])

  function toggleSort(field) {
    if (sortBy === field) setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'))
    else { setSortBy(field); setSortDir('asc') }
  }

  const totalPages = Math.max(1, Math.ceil(total / pageSize))

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold text-ink-900">Solar Panels</h1>
          <p className="text-sm text-ink-500">{total} panel{total === 1 ? '' : 's'} registered</p>
        </div>
        {isAdmin && (
          <Link to="/panels/register" className="rounded-md bg-navy-900 px-3.5 py-2 text-sm font-medium text-white hover:bg-navy-800">
            + Register Panel
          </Link>
        )}
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <div className="relative flex-1 min-w-[220px]">
          <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-ink-300" />
          <input
            value={search}
            onChange={(e) => { setSearch(e.target.value); setPage(1) }}
            placeholder="Search by name, Energy DNA ID, serial, or location…"
            className="w-full rounded-md border border-line bg-white py-2 pl-9 pr-3 text-sm outline-none focus:border-volt-500"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => { setStatusFilter(e.target.value); setPage(1) }}
          className="rounded-md border border-line bg-white px-3 py-2 text-sm outline-none focus:border-volt-500"
        >
          <option value="">All statuses</option>
          <option value="ACTIVE">Active</option>
          <option value="INACTIVE">Inactive</option>
          <option value="MAINTENANCE">Maintenance</option>
          <option value="DECOMMISSIONED">Decommissioned</option>
        </select>
      </div>

      {loading ? (
        <SkeletonTable rows={6} />
      ) : error ? (
        <EmptyState icon={SunMedium} title="Could not load panels" description={error} />
      ) : items.length === 0 ? (
        <EmptyState
          icon={SunMedium}
          title={search || statusFilter ? 'No panels match your filters' : 'No panels registered yet'}
          description={search || statusFilter ? 'Try a different search term or clear the filters.' : 'Register your first panel to start monitoring it.'}
          action={!search && !statusFilter && isAdmin && (
            <Link to="/panels/register" className="rounded-md bg-navy-900 px-3.5 py-2 text-sm font-medium text-white hover:bg-navy-800">
              + Register Panel
            </Link>
          )}
        />
      ) : (
        <div className="overflow-x-auto rounded-lg border border-line bg-white shadow-card">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-line text-left text-xs uppercase tracking-wide text-ink-500">
                <Th label="Energy DNA ID" field="energy_dna_id" sortBy={sortBy} sortDir={sortDir} onClick={toggleSort} />
                <Th label="Panel" field="name" sortBy={sortBy} sortDir={sortDir} onClick={toggleSort} />
                <th className="px-4 py-3 font-medium">Location</th>
                <th className="px-4 py-3 font-medium">Power</th>
                <th className="px-4 py-3 font-medium">Health</th>
                <Th label="Status" field="status" sortBy={sortBy} sortDir={sortDir} onClick={toggleSort} />
                <th className="px-4 py-3 font-medium">Last Reading</th>
                <th className="px-4 py-3 font-medium">Source</th>
                <th className="px-4 py-3" />
              </tr>
            </thead>
            <tbody>
              {items.map((p) => (
                <tr
                  key={p.id}
                  onClick={() => navigate(`/panels/${p.energy_dna_id}`)}
                  className="cursor-pointer border-b border-line last:border-0 hover:bg-slate-50"
                >
                  <td className="whitespace-nowrap px-4 py-3 font-mono text-xs text-ink-900">{p.energy_dna_id}</td>
                  <td className="px-4 py-3 font-medium text-ink-900">{p.name}</td>
                  <td className="px-4 py-3 text-ink-500">{p.location || '—'}</td>
                  <td className="px-4 py-3 font-mono text-ink-900">{p.last_power != null ? `${p.last_power.toFixed(1)} W` : '—'}</td>
                  <td className={`px-4 py-3 font-medium ${HEALTH_STYLES[p.health_category] || 'text-ink-500'}`}>
                    {p.health_score != null ? `${Math.round(p.health_score)} · ${p.health_category}` : '—'}
                  </td>
                  <td className="px-4 py-3">
                    <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${STATUS_STYLES[p.status]}`}>{p.status}</span>
                  </td>
                  <td className="px-4 py-3 text-ink-500">{p.last_reading_at ? new Date(p.last_reading_at).toLocaleString() : 'Never'}</td>
                  <td className="px-4 py-3"><DataSourceBadge source={p.last_data_source} /></td>
                  <td className="px-4 py-3 text-right">
                    <Link to={`/panels/${p.energy_dna_id}`} onClick={(e) => e.stopPropagation()} className="text-xs font-medium text-volt-600 hover:underline">
                      View
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>

          <div className="flex items-center justify-between border-t border-line px-4 py-3 text-sm text-ink-500">
            <span>Page {page} of {totalPages}</span>
            <div className="flex gap-2">
              <button disabled={page <= 1} onClick={() => setPage((p) => p - 1)} className="rounded-md border border-line px-3 py-1 disabled:opacity-40">Previous</button>
              <button disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)} className="rounded-md border border-line px-3 py-1 disabled:opacity-40">Next</button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

function Th({ label, field, sortBy, sortDir, onClick }) {
  const active = sortBy === field
  return (
    <th className="cursor-pointer select-none px-4 py-3 font-medium" onClick={() => onClick(field)}>
      <span className="inline-flex items-center gap-1">
        {label}
        {active && (sortDir === 'asc' ? <ChevronUp size={13} /> : <ChevronDown size={13} />)}
      </span>
    </th>
  )
}
