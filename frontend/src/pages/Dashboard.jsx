import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { SunMedium, Activity, AlertTriangle, ShieldCheck, Wrench, Zap, MessageSquare } from 'lucide-react'
import { Area, AreaChart, BarChart, Bar, CartesianGrid, Cell, Label, LabelList, Legend, Pie, PieChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import analyticsService from '../services/analyticsService'
import StatCard from '../components/StatCard'
import { SkeletonCard } from '../components/LoadingSkeleton'
import EmptyState from '../components/EmptyState'

const LEVEL_COLORS = { CRITICAL: 'text-crit-600 bg-crit-500/10', WARNING: 'text-warn-600 bg-warn-500/10', INFO: 'text-volt-600 bg-volt-500/10' }
const SMS_STATUS_COLORS = {
  SENT: 'text-good-600 bg-good-500/10',
  SIMULATED: 'text-volt-600 bg-volt-500/10',
  SUPPRESSED_COOLDOWN: 'text-ink-600 bg-slate-200',
  FAILED: 'text-crit-600 bg-crit-500/10',
  SKIPPED_NO_RECIPIENT: 'text-warn-600 bg-warn-500/10',
  SKIPPED_DISABLED: 'text-ink-500 bg-slate-100',
}
const SMS_STATUS_TEXT = {
  SENT: 'Sent',
  SIMULATED: 'Simulated',
  SUPPRESSED_COOLDOWN: 'Cooldown',
  FAILED: 'Failed',
  SKIPPED_NO_RECIPIENT: 'No Number',
  SKIPPED_DISABLED: 'Disabled',
}
const PIE_COLORS = { Excellent: '#1F9D55', Good: '#3AAE6E', Warning: '#E08A1E', Critical: '#E0384B', Unknown: '#B9C1CD' }
const DATA_SOURCE_LABELS = { REAL_SENSOR: 'Real Sensor', SIMULATION: 'Simulation', DATASET: 'Dataset' }
const FAULT_BAR_COLORS = {
  Normal: '#1F9D55',
  Degradation: '#E08A1E',
  'Open Circuit': '#E0384B',
  Shading: '#0EA5E9',
  'Short Circuit': '#8B5CF6',
}

export default function Dashboard() {
  const [summary, setSummary] = useState(null)
  const [powerTrend, setPowerTrend] = useState([])
  const [healthDist, setHealthDist] = useState([])
  const [comparison, setComparison] = useState(null)
  const [energyLoss, setEnergyLoss] = useState(null)
  const [lossPeriod, setLossPeriod] = useState('daily')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const healthPanelTotal = healthDist.reduce((total, item) => total + item.count, 0)
  const comparisonChartHeight = Math.max(260, Math.min(420, (comparison?.panels?.length || 0) * 52))
  const powerSnapshots = (comparison?.panels || [])
    .filter((panel) => panel.latest_power_w != null)
    .map((panel) => ({
      name: panel.name,
      label: panel.name.replace(/^PV\s+/, ''),
      power: panel.latest_power_w,
      source: panel.data_source,
      last_reading_at: panel.last_reading_at,
      fault_class: panel.fault_class,
    }))

  useEffect(() => {
    let cancelled = false
    async function load() {
      setLoading(true)
      setError(null)
      try {
        const [s, pt, hd, cmp, el] = await Promise.all([
          analyticsService.dashboardSummary(),
          analyticsService.powerTrend({ hours: 24 }),
          analyticsService.healthDistribution(),
          analyticsService.panelComparison(),
          analyticsService.energyLoss(),
        ])
        if (cancelled) return
        setSummary(s)
        setPowerTrend(pt.map((r) => ({ ...r, t: new Date(r.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) })))
        setHealthDist(hd)
        setComparison(cmp)
        setEnergyLoss(el)
      } catch (err) {
        if (!cancelled) setError(err.response?.data?.detail || 'Could not load dashboard data.')
      } finally {
        if (!cancelled) setLoading(false)
      }
    }
    load()
    const interval = setInterval(load, 30000)
    return () => { cancelled = true; clearInterval(interval) }
  }, [])

  if (loading && !summary) {
    return (
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-6">
        {Array.from({ length: 6 }).map((_, i) => <SkeletonCard key={i} />)}
      </div>
    )
  }

  if (error) {
    return <EmptyState icon={AlertTriangle} title="Could not load the dashboard" description={error} />
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold text-ink-900">Dashboard</h1>
          <p className="text-sm text-ink-500">Fleet overview, updated every 30s</p>
        </div>
        <Link to="/panels/register" className="rounded-md bg-navy-900 px-3.5 py-2 text-sm font-medium text-white hover:bg-navy-800">
          + Register Panel
        </Link>
      </div>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-6">
        <StatCard label="Total Panels" value={summary.total_panels} icon={SunMedium} />
        <StatCard label="Healthy" value={summary.healthy} icon={ShieldCheck} accent="good" />
        <StatCard label="Warning" value={summary.warning} icon={AlertTriangle} accent="warn" />
        <StatCard label="Critical" value={summary.critical} icon={AlertTriangle} accent="crit" />
        <StatCard label="Avg Health" value={summary.average_health ?? '--'} unit={summary.average_health != null ? '/ 100' : ''} icon={Activity} />
        <StatCard label="Total Power" value={summary.current_total_power_w?.toLocaleString() ?? '0'} unit="W" icon={Zap} accent="solar" />
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="rounded-lg border border-line bg-white p-4 shadow-card lg:col-span-2">
          <div className="mb-3 flex flex-wrap items-end justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-ink-900">
                {powerTrend.length > 0 ? 'Power trend' : powerSnapshots.length > 0 ? 'Recorded power by panel' : 'Power trend'}
              </h2>
              <p className="mt-1 text-xs text-ink-500">
                {powerTrend.length > 0
                  ? 'Fleet readings over the last 24 hours'
                  : powerSnapshots.length > 0
                  ? 'Latest stored reading per panel; dataset readings are historical snapshots, not live output.'
                  : 'Fleet readings over the last 24 hours'}
              </p>
            </div>
            {(powerTrend.length > 0 || powerSnapshots.length > 0) && (
              <span className="rounded-full bg-blue-50 px-2.5 py-1 text-[11px] font-medium text-blue-700">
                {powerTrend.length > 0 ? `${powerTrend.length} readings` : `${powerSnapshots.length} snapshots`}
              </span>
            )}
          </div>
          {powerTrend.length > 0 ? (
            <ResponsiveContainer width="100%" height={280}>
              <AreaChart data={powerTrend} margin={{ top: 8, right: 12, bottom: 4, left: 0 }}>
                <defs>
                  <linearGradient id="dashboardPowerFill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#2F82F5" stopOpacity={0.28} />
                    <stop offset="95%" stopColor="#2F82F5" stopOpacity={0.02} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 5" stroke="#E5EAF1" vertical={false} />
                <XAxis dataKey="t" tick={{ fontSize: 10, fill: '#64748B' }} minTickGap={36} axisLine={false} tickLine={false} />
                <YAxis tick={{ fontSize: 10, fill: '#64748B' }} width={46} axisLine={false} tickLine={false} />
                <Tooltip
                  cursor={{ stroke: '#94A3B8', strokeDasharray: '4 4' }}
                  contentStyle={{ fontSize: 12, borderRadius: 10, border: '1px solid #DCE3EC', boxShadow: '0 8px 24px rgba(15, 23, 42, .12)' }}
                  labelStyle={{ color: '#334155', fontWeight: 600, marginBottom: 4 }}
                  formatter={(value) => [`${Number(value).toFixed(1)} W`, 'Power']}
                />
                <Area type="monotone" dataKey="power" stroke="#2F82F5" strokeWidth={2.5} fill="url(#dashboardPowerFill)" dot={false} activeDot={{ r: 5, strokeWidth: 2, stroke: '#fff' }} name="Power" />
              </AreaChart>
            </ResponsiveContainer>
          ) : powerSnapshots.length > 0 ? (
            <>
              <ResponsiveContainer width="100%" height={280}>
                <BarChart data={powerSnapshots} layout="vertical" margin={{ top: 4, right: 42, bottom: 4, left: 0 }} barCategoryGap="24%">
                  <CartesianGrid strokeDasharray="3 5" stroke="#E5EAF1" horizontal={false} />
                  <XAxis type="number" tick={{ fontSize: 10, fill: '#64748B' }} axisLine={false} tickLine={false} unit=" W" />
                  <YAxis type="category" dataKey="label" width={108} tick={{ fontSize: 10, fill: '#475569' }} axisLine={false} tickLine={false} />
                  <Tooltip
                    cursor={{ fill: '#F1F5F9' }}
                    contentStyle={{ fontSize: 12, borderRadius: 10, border: '1px solid #DCE3EC', boxShadow: '0 8px 24px rgba(15, 23, 42, .12)' }}
                    formatter={(value) => [`${Number(value).toFixed(1)} W`, 'Recorded power']}
                    labelFormatter={(label, payload) => {
                      const snapshot = payload?.[0]?.payload
                      if (!snapshot) return label
                      const source = DATA_SOURCE_LABELS[snapshot.source] || snapshot.source || 'Unknown source'
                      const timestamp = snapshot.last_reading_at
                        ? new Date(snapshot.last_reading_at).toLocaleString()
                        : 'timestamp unavailable'
                      return `${snapshot.name} · ${snapshot.fault_class || 'Unclassified'} · ${source} · ${timestamp}`
                    }}
                  />
                  <Bar dataKey="power" name="Recorded power" fill="#2F82F5" background={{ fill: '#F1F5F9', radius: 4 }} radius={[0, 4, 4, 0]} barSize={14}>
                    {powerSnapshots.map((snapshot) => (
                      <Cell key={snapshot.name} fill={FAULT_BAR_COLORS[snapshot.fault_class] || '#2F82F5'} />
                    ))}
                    <LabelList
                      dataKey="power"
                      position="right"
                      formatter={(value) => `${Number(value).toFixed(0)} W`}
                      style={{ fill: '#334155', fontSize: 10, fontWeight: 600 }}
                    />
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
              <div className="mt-2 flex flex-wrap justify-center gap-x-3 gap-y-1.5" aria-label="Fault classification colors">
                {Object.entries(FAULT_BAR_COLORS).map(([faultClass, color]) => (
                  <span key={faultClass} className="inline-flex items-center gap-1 text-[10px] text-ink-600">
                    <span className="h-2 w-2 rounded-full" style={{ backgroundColor: color }} />
                    {faultClass}
                  </span>
                ))}
              </div>
              <p className="mt-2 text-center text-[11px] text-ink-500">
                Historical snapshots only. No recent telemetry is available for the 24-hour trend.
              </p>
            </>
          ) : (
            <EmptyState icon={Activity} title="No telemetry yet" description="Power trend will appear once panels start reporting readings." />
          )}
        </div>

        <div className="rounded-lg border border-line bg-white p-4 shadow-card">
          <div className="mb-3 flex items-end justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-ink-900">Health distribution</h2>
              <p className="mt-1 text-xs text-ink-500">Calculated panel health categories</p>
            </div>
            {healthPanelTotal > 0 && <span className="rounded-full bg-slate-100 px-2.5 py-1 text-[11px] text-ink-600">{healthPanelTotal} panels</span>}
          </div>
          {healthDist.every((d) => d.count === 0) || healthDist.length === 0 ? (
            <EmptyState icon={ShieldCheck} title="No predictions yet" description="Health categories will appear once AI predictions run." />
          ) : (
            <ResponsiveContainer width="100%" height={280}>
              <PieChart>
                <Pie data={healthDist} dataKey="count" nameKey="category" innerRadius={54} outerRadius={88} paddingAngle={3} cornerRadius={4} stroke="#fff" strokeWidth={3}>
                  {healthDist.map((d, i) => <Cell key={i} fill={PIE_COLORS[d.category] || '#B9C1CD'} />)}
                  <Label value={healthPanelTotal} position="center" dy={-8} fill="#172033" fontSize={22} fontWeight={700} />
                  <Label value="panels" position="center" dy={14} fill="#64748B" fontSize={11} />
                </Pie>
                <Tooltip
                  contentStyle={{ fontSize: 12, borderRadius: 10, border: '1px solid #DCE3EC', boxShadow: '0 8px 24px rgba(15, 23, 42, .12)' }}
                  formatter={(value, name) => [`${value} panels`, name]}
                />
                <Legend verticalAlign="bottom" height={28} iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 10, color: '#475569' }} />
              </PieChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="rounded-lg border border-line bg-white p-4 shadow-card">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-ink-900">Recent alerts</h2>
            <Link to="/alerts" className="text-xs font-medium text-volt-600 hover:underline">View all</Link>
          </div>
          {summary.recent_alerts.length === 0 ? (
            <p className="py-6 text-center text-sm text-ink-500">No alerts recorded yet.</p>
          ) : (
            <ul className="divide-y divide-line">
              {summary.recent_alerts.map((a) => (
                <li key={a.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5">
                  <span className="min-w-0 flex-1 break-words text-sm text-ink-900">{a.message}</span>
                  <span className={`ml-2 flex-shrink-0 rounded-full px-2 py-0.5 text-[11px] font-medium ${LEVEL_COLORS[a.level] || ''}`}>
                    {a.level}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="rounded-lg border border-line bg-white p-4 shadow-card">
          <div className="mb-3 flex items-center gap-2">
            <Wrench size={15} className="text-ink-500" />
            <h2 className="text-sm font-semibold text-ink-900">Maintenance due</h2>
          </div>
          <div className="flex items-center gap-3">
            <span className="font-mono text-3xl font-semibold text-ink-900">{summary.maintenance_due}</span>
            <span className="text-sm text-ink-500">open or in-progress record{summary.maintenance_due === 1 ? '' : 's'}</span>
          </div>
          <Link to="/maintenance" className="mt-3 inline-block text-xs font-medium text-volt-600 hover:underline">
            Go to Maintenance →
          </Link>
        </div>
      </div>

      {/* Solar Panel / String Performance Comparison */}
      <div className="rounded-lg border border-line bg-white p-4 shadow-card space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-ink-900">Solar Panel &amp; String Performance Comparison</h2>
            <p className="text-xs text-ink-500">
              {comparison?.summary_note || 'Compare efficiency, average power, calculated health index, and fault state across registered panels/strings.'}
            </p>
          </div>
          <Link to="/panels/register" className="text-xs font-medium text-volt-600 hover:underline">
            + Register Panel / String →
          </Link>
        </div>

        {comparison?.panels?.length ? (
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
            <div className="lg:col-span-1" style={{ height: comparisonChartHeight }}>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart layout="vertical" data={comparison.panels.map((p) => ({
                  label: p.name,
                  efficiency: p.avg_efficiency_pct ?? 0,
                  health: p.health_score ?? 0,
                }))} margin={{ top: 8, right: 18, bottom: 4, left: 0 }} barCategoryGap="28%">
                  <CartesianGrid strokeDasharray="3 5" stroke="#E5EAF1" horizontal={false} />
                  <XAxis type="number" domain={[0, 120]} tick={{ fontSize: 10, fill: '#64748B' }} axisLine={false} tickLine={false} />
                  <YAxis type="category" dataKey="label" width={94} tick={{ fontSize: 10, fill: '#475569' }} axisLine={false} tickLine={false} />
                  <Tooltip
                    cursor={{ fill: '#F1F5F9' }}
                    contentStyle={{ fontSize: 11, borderRadius: 10, border: '1px solid #DCE3EC', boxShadow: '0 8px 24px rgba(15, 23, 42, .12)' }}
                    formatter={(value, name) => [`${Number(value).toFixed(1)}${name === 'Efficiency' ? '%' : ' / 100'}`, name]}
                  />
                  <Legend verticalAlign="top" align="right" height={30} iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 10, color: '#475569' }} />
                  <Bar dataKey="efficiency" name="Efficiency" fill="#2F82F5" radius={[0, 4, 4, 0]} barSize={9} />
                  <Bar dataKey="health" name="Health Index" fill="#1F9D55" radius={[0, 4, 4, 0]} barSize={9} />
                </BarChart>
              </ResponsiveContainer>
            </div>

            <div className="overflow-x-auto lg:col-span-2">
              <table className="w-full text-xs">
                <thead>
                  <tr className="border-b border-line text-left uppercase tracking-wide text-ink-500">
                    <th className="py-2 pr-3 font-medium">Panel / String</th>
                    <th className="py-2 px-2 font-medium text-right">Avg Power</th>
                    <th className="py-2 px-2 font-medium text-right">Efficiency</th>
                    <th className="py-2 px-2 font-medium text-right">Health</th>
                    <th className="py-2 px-2 font-medium">Fault</th>
                    <th className="py-2 px-2 font-medium text-right">Gap vs Best</th>
                    <th className="py-2 pl-2 font-medium">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {comparison.panels.map((p) => (
                    <tr key={p.panel_id}>
                      <td className="py-2 pr-3">
                        <Link to={`/panels/${p.energy_dna_id}`} className="font-medium text-volt-600 hover:underline">
                          {p.name}
                        </Link>
                        <div className="font-mono text-[11px] text-ink-500">{p.energy_dna_id}</div>
                      </td>
                      <td className="py-2 px-2 text-right font-mono text-ink-900">
                        {p.avg_power_w != null ? `${p.avg_power_w} W` : '—'}
                      </td>
                      <td className="py-2 px-2 text-right font-mono text-ink-900">
                        {p.avg_efficiency_pct != null ? `${p.avg_efficiency_pct}%` : '—'}
                      </td>
                      <td className="py-2 px-2 text-right font-mono text-ink-900">
                        {p.health_score != null ? `${p.health_score}` : '—'}
                      </td>
                      <td className="py-2 px-2 text-ink-700">{p.fault_class || '—'}</td>
                      <td className="py-2 px-2 text-right font-mono text-ink-700">
                        {p.efficiency_gap_pct != null ? (p.efficiency_gap_pct > 0 ? `-${p.efficiency_gap_pct}%` : 'Best') : '—'}
                      </td>
                      <td className="py-2 pl-2">
                        <span className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                          p.performance_status === 'POOR'
                            ? 'bg-crit-500/10 text-crit-600'
                            : p.performance_status === 'GOOD'
                            ? 'bg-good-500/10 text-good-600'
                            : 'bg-slate-200 text-ink-600'
                        }`}>
                          {p.performance_status === 'POOR' ? 'Poor / Underperforming' : p.performance_status === 'GOOD' ? 'Good' : 'No Data'}
                        </span>
                        {p.data_source && (
                          <div className="mt-1 text-[10px] text-ink-500">
                            {DATA_SOURCE_LABELS[p.data_source] || p.data_source}
                          </div>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        ) : (
          <p className="py-4 text-center text-xs text-ink-500">No panels registered yet.</p>
        )}
      </div>

      {/* Estimated Energy Loss Module (Formula-Derived — Not Directly Measured) */}
      <div className="rounded-lg border border-line bg-white p-4 shadow-card space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-sm font-semibold text-ink-900">Estimated Energy Loss</h2>
              <span className="rounded-full bg-warn-500/10 px-2.5 py-0.5 text-[11px] font-medium text-warn-600">
                Formula-Estimated (Not Directly Measured)
              </span>
            </div>
            <p className="text-xs text-ink-500">
              Compares actual generation against expected output under comparable irradiance and temperature (Wh / kWh).
            </p>
            {energyLoss?.data_sources?.includes('SIMULATION') && (
              <p className="mt-1 text-[11px] font-medium text-warn-600">
                Includes simulated telemetry; results are illustrative, not live sensor readings.
              </p>
            )}
          </div>
          <div className="flex items-center gap-1 rounded-md border border-line bg-slate-50 p-0.5 text-xs">
            {['daily', 'weekly', 'monthly'].map((gran) => (
              <button
                key={gran}
                type="button"
                onClick={() => setLossPeriod(gran)}
                className={`rounded px-2.5 py-1 capitalize font-medium ${
                  lossPeriod === gran ? 'bg-navy-900 text-white' : 'text-ink-600 hover:text-ink-900'
                }`}
              >
                {gran}
              </button>
            ))}
          </div>
        </div>

        {!energyLoss?.available ? (
          <div className="rounded-md border border-line bg-slate-50 p-4 text-xs text-ink-600">
            <span className="font-semibold text-ink-900">Estimation Unavailable:</span>{' '}
            {energyLoss?.unavailable_reason || 'Insufficient historical telemetry with irradiance and temperature references.'}
          </div>
        ) : (
          <>
            <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
              <div className="rounded-md border border-line bg-slate-50/70 p-3">
                <span className="text-[11px] uppercase tracking-wide text-ink-500">Estimated Energy Loss</span>
                <div className="mt-1 font-mono text-lg font-semibold text-crit-600">
                  {energyLoss.total_estimated_loss_wh >= 1000
                    ? `${energyLoss.total_estimated_loss_kwh} kWh`
                    : `${energyLoss.total_estimated_loss_wh} Wh`}
                </div>
                <div className="text-[11px] text-ink-500">{energyLoss.total_estimated_loss_kwh} kWh ({energyLoss.overall_loss_pct}% deficit)</div>
              </div>
              <div className="rounded-md border border-line bg-slate-50/70 p-3">
                <span className="text-[11px] uppercase tracking-wide text-ink-500">Expected Output (Ref)</span>
                <div className="mt-1 font-mono text-lg font-semibold text-ink-900">{energyLoss.total_expected_wh} Wh</div>
                <div className="text-[11px] text-ink-500">Irradiance + Temp adjusted</div>
              </div>
              <div className="rounded-md border border-line bg-slate-50/70 p-3">
                <span className="text-[11px] uppercase tracking-wide text-ink-500">Actual Output</span>
                <div className="mt-1 font-mono text-lg font-semibold text-good-600">{energyLoss.total_actual_wh} Wh</div>
                <div className="text-[11px] text-ink-500">Measured V &times; I integration</div>
              </div>
              <div className="rounded-md border border-line bg-slate-50/70 p-3">
                <span className="text-[11px] uppercase tracking-wide text-ink-500">Top Loss Fault</span>
                <div className="mt-1 text-sm font-semibold text-ink-900">
                  {energyLoss.significant_fault_losses?.find((f) => f.is_significant)?.fault_class || 'None highlighted'}
                </div>
                <div className="text-[11px] text-ink-500">Significant loss (&ge;10% share)</div>
              </div>
            </div>

            {/* Separate Summaries for PV-STRING-S1 and PV-STRING-S2 */}
            <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
              {['PV-STRING-S1', 'PV-STRING-S2'].map((strKey) => {
                const sData = energyLoss.string_summaries?.[strKey]
                return (
                  <div key={strKey} className="rounded-md border border-line p-3 bg-slate-50/40">
                    <div className="flex items-center justify-between">
                      <span className="font-mono text-xs font-semibold text-ink-900">{strKey}</span>
                      <span className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${sData?.available ? 'bg-volt-500/10 text-volt-600' : 'bg-slate-200 text-ink-600'}`}>
                        {sData?.available ? `${sData.estimated_loss_wh} Wh (${sData.estimated_loss_kwh} kWh)` : 'Unavailable'}
                      </span>
                    </div>
                    {sData?.available ? (
                      <p className="mt-1 text-xs text-ink-600">
                        Expected {sData.expected_energy_wh} Wh vs. Actual {sData.actual_energy_wh} Wh ({sData.loss_pct}% loss)
                        {sData.primary_loss_fault ? ` · Primary Fault: ${sData.primary_loss_fault}` : ''}
                      </p>
                    ) : (
                      <p className="mt-1 text-xs text-ink-500">
                        {sData?.unavailable_reason || `No historical telemetry available for ${strKey}.`}
                      </p>
                    )}
                  </div>
                )
              })}
            </div>

            {/* Daily / Weekly / Monthly Graph + Fault Breakdown */}
            <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
              <div className="h-[290px] lg:col-span-2">
                {(energyLoss.trends?.[lossPeriod]?.length || 0) === 0 ? (
                  <p className="py-12 text-center text-xs text-ink-500">No trend intervals for selected period.</p>
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={energyLoss.trends[lossPeriod]} margin={{ top: 8, right: 12, bottom: 4, left: 0 }} barCategoryGap="24%">
                      <CartesianGrid strokeDasharray="3 5" stroke="#E5EAF1" vertical={false} />
                      <XAxis dataKey="period" tick={{ fontSize: 10, fill: '#64748B' }} axisLine={false} tickLine={false} />
                      <YAxis tick={{ fontSize: 10, fill: '#64748B' }} width={48} axisLine={false} tickLine={false} tickFormatter={(value) => Number(value).toLocaleString()} />
                      <Tooltip
                        cursor={{ fill: '#F1F5F9' }}
                        contentStyle={{ fontSize: 11, borderRadius: 10, border: '1px solid #DCE3EC', boxShadow: '0 8px 24px rgba(15, 23, 42, .12)' }}
                        formatter={(value, name) => [`${Number(value).toLocaleString()} Wh`, name]}
                      />
                      <Legend verticalAlign="top" align="right" height={30} iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 10, color: '#475569' }} />
                      <ReferenceLine y={0} stroke="#CBD5E1" />
                      <Bar dataKey="expected_wh" name="Expected" fill="#94A3B8" radius={[5, 5, 0, 0]} />
                      <Bar dataKey="actual_wh" name="Actual" fill="#1F9D55" radius={[5, 5, 0, 0]} />
                      <Bar dataKey="loss_wh" name="Estimated loss" fill="#E0384B" radius={[5, 5, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                )}
              </div>

              <div className="overflow-x-auto">
                <h3 className="mb-2 text-xs font-semibold text-ink-800">Loss by Fault Condition</h3>
                <table className="w-full text-xs">
                  <thead>
                    <tr className="border-b border-line text-left uppercase tracking-wide text-ink-500">
                      <th className="py-1.5 font-medium">Fault</th>
                      <th className="py-1.5 font-medium text-right">Est. Loss</th>
                      <th className="py-1.5 font-medium text-right">Share</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line">
                    {(energyLoss.significant_fault_losses || []).map((f) => (
                      <tr key={f.fault_class} className={f.is_significant ? 'bg-crit-500/5' : ''}>
                        <td className="py-1.5 font-medium text-ink-900">
                          {f.fault_class}
                          {f.is_significant && (
                            <span className="ml-1.5 rounded bg-crit-500/10 px-1.5 py-0.5 text-[10px] font-semibold text-crit-600">
                              High Loss
                            </span>
                          )}
                        </td>
                        <td className="py-1.5 text-right font-mono text-ink-800">{f.loss_wh} Wh</td>
                        <td className="py-1.5 text-right font-mono text-ink-600">{f.share_pct}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </>
        )}

        {/* Formula & Assumptions Disclosure */}
        {energyLoss?.methodology && (
          <div className="rounded-md border border-line bg-slate-50 px-3 py-2 text-[11px] text-ink-600 space-y-1">
            <div>
              <span className="font-semibold text-ink-800">Formula:</span>{' '}
              <span className="font-mono">{energyLoss.methodology.expected_power_formula}</span> ·{' '}
              <span className="font-mono">{energyLoss.methodology.power_loss_formula}</span>
            </div>
            <div>
              <span className="font-semibold text-ink-800">Assumptions:</span>{' '}
              {energyLoss.methodology.assumptions.join(' ')}
            </div>
          </div>
        )}
      </div>

      {/* Real-Time SMS Alert Status & History */}
      <div className="rounded-lg border border-line bg-white p-4 shadow-card">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <MessageSquare size={15} className="text-volt-600" />
            <div>
              <h2 className="text-sm font-semibold text-ink-900">SMS Alert Notifications &amp; History</h2>
              <p className="text-xs text-ink-500">
                {summary.sms_summary?.effective_recipients?.length
                  ? `Recipients: ${summary.sms_summary.effective_recipients.join(', ')} · Mode: ${summary.sms_summary.active_provider} · Cooldown: Critical ${summary.sms_summary.critical_cooldown_minutes}m / Warning ${summary.sms_summary.warning_cooldown_minutes}m`
                  : 'No mobile number registered yet — add a number to your Admin/User account or Alerts settings'}
              </p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <span className={`rounded-full px-2.5 py-0.5 text-[11px] font-medium ${summary.sms_summary?.is_enabled ? 'bg-good-500/10 text-good-600' : 'bg-slate-200 text-ink-600'}`}>
              {summary.sms_summary?.is_enabled ? 'SMS Active' : 'SMS Disabled'}
            </span>
            <span className="rounded-full bg-volt-500/10 px-2.5 py-0.5 text-[11px] font-medium text-volt-600">
              Dispatched: {summary.sms_summary?.counts?.dispatched ?? 0}
            </span>
            <span className="rounded-full bg-slate-200 px-2.5 py-0.5 text-[11px] font-medium text-ink-600">
              Cooldown Suppressed: {summary.sms_summary?.counts?.SUPPRESSED_COOLDOWN ?? 0}
            </span>
            <Link to="/alerts" className="text-xs font-medium text-volt-600 hover:underline ml-1">
              Manage SMS Settings →
            </Link>
          </div>
        </div>
        {!summary.sms_summary?.recent_sms?.length ? (
          <p className="py-4 text-center text-sm text-ink-500">No SMS notifications dispatched yet.</p>
        ) : (
          <ul className="divide-y divide-line">
            {summary.sms_summary.recent_sms.map((s) => (
              <li key={s.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5">
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${LEVEL_COLORS[s.severity] || ''}`}>
                      {s.severity}
                    </span>
                    <span className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${SMS_STATUS_COLORS[s.status] || ''}`}>
                      {SMS_STATUS_TEXT[s.status] || s.status}
                    </span>
                    {s.energy_dna_id && (
                      <span className="font-mono text-xs text-ink-700">{s.energy_dna_id}</span>
                    )}
                    <span className="text-xs text-ink-500">{new Date(s.created_at).toLocaleString()}</span>
                  </div>
                  <p className="mt-1 truncate text-xs text-ink-800">{s.display_message_body ?? s.message_body}</p>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>

      <div className="rounded-lg border border-line bg-white p-4 shadow-card">
        <div className="mb-3 flex items-center justify-between">
          <div>
            <h2 className="text-sm font-semibold text-ink-900">System Capabilities &amp; Methodology</h2>
            <p className="text-xs text-ink-500">Transparent status of active models, formula-based metrics, and unvalidated targets</p>
          </div>
        </div>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <div className="rounded-md border border-line bg-slate-50/70 p-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-ink-900">Fault Detection</span>
              <span className="rounded-full bg-good-500/10 px-2 py-0.5 text-[11px] font-medium text-good-600">Active</span>
            </div>
            <p className="mt-1 text-xs text-ink-500">ML classification</p>
          </div>
          <div className="rounded-md border border-line bg-slate-50/70 p-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-ink-900">Degradation</span>
              <span className="rounded-full bg-good-500/10 px-2 py-0.5 text-[11px] font-medium text-good-600">Available</span>
            </div>
            <p className="mt-1 text-xs text-ink-500">Dataset labels</p>
          </div>
          <div className="rounded-md border border-line bg-slate-50/70 p-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-ink-900">Health Index</span>
              <span className="rounded-full bg-volt-500/10 px-2 py-0.5 text-[11px] font-medium text-volt-600">Calculated</span>
            </div>
            <p className="mt-1 text-xs text-ink-500">Formula-based</p>
          </div>
          <div className="rounded-md border border-line bg-slate-50/70 p-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-ink-900">RUL</span>
              <span className="rounded-full bg-slate-200 px-2 py-0.5 text-[11px] font-medium text-ink-600">Unavailable</span>
            </div>
            <p className="mt-1 text-xs text-ink-500">Not validated</p>
          </div>
          <div className="rounded-md border border-line bg-slate-50/70 p-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-ink-900">Cognitive Digital Twin</span>
              <span className="rounded-full bg-solar-500/10 px-2 py-0.5 text-[11px] font-medium text-solar-700">Active</span>
            </div>
            <p className="mt-1 text-xs text-ink-500">Monitoring-based twin: status, parameters, faults &amp; calculated health history</p>
          </div>
        </div>
      </div>
    </div>
  )
}
