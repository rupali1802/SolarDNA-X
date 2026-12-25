/**
 * Semicircle instrument-style gauge -- the product's signature visual
 * element. Health score is the number every role checks first, so it
 * gets a real gauge (like a physical panel meter) instead of a generic
 * progress bar. Colour bands mirror the configurable thresholds in
 * backend/app/core/config.py (§17).
 */
export default function HealthGauge({ score, size = 108, strokeWidth = 11, label = true }) {
  const hasScore = score !== null && score !== undefined
  const clamped = Math.max(0, Math.min(100, hasScore ? score : 0))
  const radius = (size - strokeWidth) / 2
  const circumference = Math.PI * radius
  const offset = circumference * (1 - clamped / 100)
  const center = size / 2

  const color = !hasScore ? '#B9C1CD'
    : clamped >= 90 ? '#1F9D55'
    : clamped >= 75 ? '#3AAE6E'
    : clamped >= 50 ? '#E08A1E'
    : '#E0384B'

  const category = !hasScore ? 'No data'
    : clamped >= 90 ? 'Excellent'
    : clamped >= 75 ? 'Good'
    : clamped >= 50 ? 'Warning'
    : 'Critical'

  return (
    <div className="inline-flex flex-col items-center">
      <svg width={size} height={size / 2 + strokeWidth} viewBox={`0 0 ${size} ${size / 2 + strokeWidth}`}>
        <path
          d={`M ${strokeWidth / 2} ${center} A ${radius} ${radius} 0 0 1 ${size - strokeWidth / 2} ${center}`}
          fill="none" stroke="#E2E6EC" strokeWidth={strokeWidth} strokeLinecap="round"
        />
        {hasScore && (
          <path
            d={`M ${strokeWidth / 2} ${center} A ${radius} ${radius} 0 0 1 ${size - strokeWidth / 2} ${center}`}
            fill="none" stroke={color} strokeWidth={strokeWidth} strokeLinecap="round"
            strokeDasharray={circumference} strokeDashoffset={offset}
            style={{ transition: 'stroke-dashoffset 0.6s ease, stroke 0.6s ease' }}
          />
        )}
      </svg>
      <div className="-mt-7 text-center">
        <div className="font-mono text-2xl font-semibold text-ink-900">{hasScore ? Math.round(clamped) : '--'}</div>
        {label && <div className="text-[11px] font-medium tracking-wide" style={{ color }}>{category.toUpperCase()}</div>}
      </div>
    </div>
  )
}
