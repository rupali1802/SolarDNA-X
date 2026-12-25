const ACCENTS = {
  ink: 'text-ink-900',
  good: 'text-good-600',
  warn: 'text-warn-600',
  crit: 'text-crit-600',
  solar: 'text-solar-600',
}

export default function StatCard({ label, value, unit, icon: Icon, accent = 'ink' }) {
  return (
    <div className="rounded-lg border border-line bg-white p-4 shadow-card">
      <div className="flex items-center justify-between">
        <span className="text-xs font-medium uppercase tracking-wide text-ink-500">{label}</span>
        {Icon && <Icon size={16} className="text-ink-300" />}
      </div>
      <div className={`mt-2 font-mono text-2xl font-semibold ${ACCENTS[accent]}`}>
        {value}
        {unit && <span className="ml-1 text-sm font-normal text-ink-500">{unit}</span>}
      </div>
    </div>
  )
}
