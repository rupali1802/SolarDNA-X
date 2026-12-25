export function SkeletonLine({ className = '' }) {
  return <div className={`animate-pulse rounded bg-slate-200 ${className}`} />
}

export function SkeletonCard() {
  return (
    <div className="rounded-lg border border-line bg-white p-4 shadow-card">
      <SkeletonLine className="h-3 w-20" />
      <SkeletonLine className="mt-3 h-7 w-16" />
    </div>
  )
}

export function SkeletonTable({ rows = 5 }) {
  return (
    <div className="rounded-lg border border-line bg-white p-4 shadow-card">
      {Array.from({ length: rows }).map((_, i) => (
        <SkeletonLine key={i} className="mb-3 h-4 w-full last:mb-0" />
      ))}
    </div>
  )
}
