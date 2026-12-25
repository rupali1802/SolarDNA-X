const CONFIG = {
  REAL_SENSOR: { label: 'Real Sensor', dot: 'bg-good-500', text: 'text-good-600' },
  SIMULATION: { label: 'Simulation', dot: 'bg-volt-500', text: 'text-volt-600' },
  DATASET: { label: 'Dataset', dot: 'bg-ink-300', text: 'text-ink-500' },
}

/** Makes REAL_SENSOR / SIMULATION / DATASET visually unmistakable
 * everywhere telemetry is shown -- never blur these (§30, §53, §66). */
export default function DataSourceBadge({ source, className = '' }) {
  const cfg = CONFIG[source] || { label: source || 'Unknown', dot: 'bg-ink-300', text: 'text-ink-500' }
  return (
    <span className={`inline-flex items-center gap-1.5 text-xs font-medium ${cfg.text} ${className}`}>
      <span className={`h-1.5 w-1.5 rounded-full ${cfg.dot}`} />
      {cfg.label}
    </span>
  )
}
