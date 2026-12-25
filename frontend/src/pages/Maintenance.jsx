import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Wrench, CheckCircle2 } from 'lucide-react'
import maintenanceService from '../services/maintenanceService'
import { useToast } from '../components/Toast'
import EmptyState from '../components/EmptyState'
import { SkeletonTable } from '../components/LoadingSkeleton'

const STATUS_TABS = ['All', 'OPEN', 'IN_PROGRESS', 'RESOLVED', 'CANCELLED']
const PRIORITY_STYLES = {
  LOW: 'bg-slate-100 text-ink-500', MEDIUM: 'bg-volt-500/10 text-volt-600',
  HIGH: 'bg-warn-500/10 text-warn-600', CRITICAL: 'bg-crit-500/10 text-crit-600',
}

export default function Maintenance() {
  const { push } = useToast()
  const [records, setRecords] = useState([])
  const [statusFilter, setStatusFilter] = useState('All')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  async function load() {
    setLoading(true)
    setError(null)
    try {
      const params = statusFilter === 'All' ? {} : { status: statusFilter }
      setRecords(await maintenanceService.list(params))
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not load maintenance records.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, [statusFilter])

  async function resolve(id) {
    try {
      await maintenanceService.update(id, { status: 'RESOLVED' })
      push('Marked as resolved', 'success')
      load()
    } catch {
      push('Could not update the record.', 'error')
    }
  }

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-ink-900">Maintenance</h1>
        <p className="text-sm text-ink-500">Auto-generated recommendations and manually logged work, fleet-wide.</p>
      </div>

      <div className="flex gap-1 overflow-x-auto border-b border-line">
        {STATUS_TABS.map((s) => (
          <button
            key={s}
            onClick={() => setStatusFilter(s)}
            className={`whitespace-nowrap border-b-2 px-3.5 py-2.5 text-sm font-medium transition-colors ${
              statusFilter === s ? 'border-solar-500 text-ink-900' : 'border-transparent text-ink-500 hover:text-ink-900'
            }`}
          >
            {s.replace('_', ' ')}
          </button>
        ))}
      </div>

      {loading ? (
        <SkeletonTable rows={6} />
      ) : error ? (
        <EmptyState icon={Wrench} title="Could not load maintenance" description={error} />
      ) : records.length === 0 ? (
        <EmptyState icon={Wrench} title="No records" description="Nothing here yet for this filter." />
      ) : (
        <div className="overflow-x-auto rounded-lg border border-line bg-white shadow-card">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-line text-left text-xs uppercase tracking-wide text-ink-500">
                <th className="px-4 py-3 font-medium">Panel</th>
                <th className="px-4 py-3 font-medium">Issue</th>
                <th className="px-4 py-3 font-medium">Recommendation</th>
                <th className="px-4 py-3 font-medium">Priority</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 font-medium">Source</th>
                <th className="px-4 py-3 font-medium">Date</th>
                <th className="px-4 py-3" />
              </tr>
            </thead>
            <tbody>
              {records.map((r) => (
                <tr key={r.id} className="border-b border-line last:border-0 hover:bg-slate-50">
                  <td className="px-4 py-3">
                    <Link to={`/panels/${r.energy_dna_id}`} className="font-mono text-xs text-volt-600 hover:underline">{r.energy_dna_id}</Link>
                    <div className="text-ink-900">{r.panel_name}</div>
                  </td>
                  <td className="px-4 py-3 text-ink-900">{r.issue}</td>
                  <td className="px-4 py-3 text-ink-500">{r.recommendation}</td>
                  <td className="px-4 py-3"><span className={`rounded-full px-2 py-0.5 text-xs font-medium ${PRIORITY_STYLES[r.priority]}`}>{r.priority}</span></td>
                  <td className="px-4 py-3 text-ink-500">{r.status}</td>
                  <td className="px-4 py-3 text-ink-500">{r.auto_generated ? 'Auto-detected' : 'Manual'}</td>
                  <td className="px-4 py-3 text-ink-500">{new Date(r.generated_at).toLocaleDateString()}</td>
                  <td className="px-4 py-3 text-right">
                    {r.status !== 'RESOLVED' && r.status !== 'CANCELLED' && (
                      <button onClick={() => resolve(r.id)} className="flex items-center gap-1 text-xs font-medium text-good-600 hover:underline">
                        <CheckCircle2 size={13} /> Resolve
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
