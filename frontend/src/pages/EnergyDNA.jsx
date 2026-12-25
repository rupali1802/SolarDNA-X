import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Dna, ArrowRight } from 'lucide-react'
import energyDNAService from '../services/energyDNAService'
import HealthGauge from '../components/HealthGauge'
import DataSourceBadge from '../components/DataSourceBadge'
import EmptyState from '../components/EmptyState'
import { SkeletonCard } from '../components/LoadingSkeleton'

export default function EnergyDNA() {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    energyDNAService.list()
      .then(setItems)
      .catch((err) => setError(err.response?.data?.detail || 'Could not load Energy DNA profiles.'))
      .finally(() => setLoading(false))
  }, [])

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-ink-900">Energy DNA</h1>
        <p className="text-sm text-ink-500">Every panel's identity + lifecycle profile, in one place.</p>
      </div>

      {loading ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }).map((_, i) => <SkeletonCard key={i} />)}
        </div>
      ) : error ? (
        <EmptyState icon={Dna} title="Could not load Energy DNA" description={error} />
      ) : items.length === 0 ? (
        <EmptyState icon={Dna} title="No panels yet" description="Register a panel to generate its Energy DNA profile." />
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {items.map((d) => (
            <Link
              key={d.energy_dna_id}
              to={`/energy-dna/${d.energy_dna_id}`}
              className="group flex min-w-0 items-center justify-between gap-3 rounded-lg border border-line bg-white p-4 shadow-card transition-shadow hover:shadow-lg"
            >
              <div className="min-w-0 flex-1">
                <p className="break-all font-mono text-xs text-ink-500">{d.energy_dna_id}</p>
                <p className="mt-0.5 break-words font-medium text-ink-900">{d.manufacturer || 'Unregistered manufacturer'} {d.model}</p>
                <p className="mt-1 break-all text-xs text-ink-500">{d.serial_number}</p>
                <div className="mt-2"><DataSourceBadge source={d.last_data_source} /></div>
              </div>
              <div className="flex shrink-0 items-center gap-2">
                <HealthGauge score={d.health_score} size={64} label={false} />
                <ArrowRight size={15} className="text-ink-300 transition-transform group-hover:translate-x-0.5" />
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  )
}
