import { useEffect, useMemo, useState } from 'react'
import { useParams, useNavigate, Link } from 'react-router-dom'
import QRCode from 'react-qr-code'
import {
  ArrowLeft, Zap, Thermometer, Sun, Gauge, Activity, Wrench, Clock, Dna,
  AlertTriangle, FileDown, Plus, Wifi, WifiOff, CheckCircle2, Cpu,
} from 'lucide-react'
import { Area, BarChart, Bar, CartesianGrid, Cell, ComposedChart, Legend, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

import panelService from '../services/panelService'
import energyDNAService from '../services/energyDNAService'
import predictionService from '../services/predictionService'
import telemetryService from '../services/telemetryService'
import maintenanceService from '../services/maintenanceService'
import reportService from '../services/reportService'
import usePanelWebSocket from '../hooks/useWebSocket'
import { useToast } from '../components/Toast'
import HealthGauge from '../components/HealthGauge'
import DataSourceBadge from '../components/DataSourceBadge'
import DigitalTwinVisualization from '../components/DigitalTwinVisualization'
import EmptyState from '../components/EmptyState'
import { SkeletonCard } from '../components/LoadingSkeleton'

const TABS = ['Overview', 'Monitoring', 'Energy DNA', 'AI Insights', 'Digital Twin', 'Maintenance', 'History']

export default function PanelDetails() {
  const { energyDnaId } = useParams()
  const navigate = useNavigate()
  const { push } = useToast()

  const [panel, setPanel] = useState(null)
  const [dna, setDna] = useState(null)
  const [predictions, setPredictions] = useState(null)
  const [readings, setReadings] = useState([])
  const [timeline, setTimeline] = useState([])
  const [maintenance, setMaintenance] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [tab, setTab] = useState('Overview')
  const [flash, setFlash] = useState(false)

  const { lastMessage, connected } = usePanelWebSocket(panel ? energyDnaId : null)

  async function loadAll() {
    setLoading(true)
    setError(null)
    try {
      const p = await panelService.get(energyDnaId)
      const [d, pred, r, t, m] = await Promise.all([
        energyDNAService.get(energyDnaId),
        predictionService.latest(energyDnaId),
        telemetryService.recent(energyDnaId, 100),
        energyDNAService.timeline(energyDnaId),
        maintenanceService.list({ panel_id: p.id }),
      ])
      setPanel(p); setDna(d); setPredictions(pred); setReadings(r); setTimeline(t.events); setMaintenance(m)
    } catch (err) {
      setError(err.response?.status === 404 ? 'This panel does not exist.' : 'Could not load panel data.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { loadAll() /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, [energyDnaId])

  // merge live WebSocket pushes into the Energy DNA snapshot without a full refetch
  useEffect(() => {
    if (!lastMessage || lastMessage.type !== 'panel_update') return
    setDna((prev) => (prev ? {
      ...prev,
      last_voltage: lastMessage.voltage,
      last_current: lastMessage.current,
      last_power: lastMessage.power,
      last_temperature: lastMessage.temperature,
      last_irradiance: lastMessage.irradiance,
      last_efficiency: lastMessage.efficiency,
      last_data_source: lastMessage.data_source,
      last_reading_at: lastMessage.last_reading_at,
      health_score: lastMessage.health_score,
      health_category: lastMessage.health_category,
      fault_class: lastMessage.fault_class,
      fault_probability: lastMessage.fault_probability,
      rul_years: lastMessage.rul_years,
      rul_is_prototype: lastMessage.rul_is_prototype,
    } : prev))
    if (lastMessage.last_reading_at) {
      const reading = {
        timestamp: lastMessage.last_reading_at,
        voltage: lastMessage.voltage,
        current: lastMessage.current,
        power: lastMessage.power,
        temperature: lastMessage.temperature,
        irradiance: lastMessage.irradiance,
        source: lastMessage.data_source,
      }
      setReadings((previous) => [
        reading,
        ...previous.filter((item) => item.timestamp !== reading.timestamp),
      ].slice(0, 100))
    }
    setFlash(true)
    const t = setTimeout(() => setFlash(false), 1200)
    return () => clearTimeout(t)
  }, [lastMessage])

  if (loading) {
    return <div className="grid grid-cols-3 gap-4">{Array.from({ length: 6 }).map((_, i) => <SkeletonCard key={i} />)}</div>
  }
  if (error || !panel) {
    return <EmptyState icon={AlertTriangle} title="Could not load panel" description={error} action={
      <button onClick={() => navigate('/panels')} className="rounded-md bg-navy-900 px-3.5 py-2 text-sm font-medium text-white">Back to Panels</button>
    } />
  }

  return (
    <div className="space-y-4">
      <button onClick={() => navigate('/panels')} className="flex items-center gap-1.5 text-sm text-ink-500 hover:text-ink-900">
        <ArrowLeft size={15} /> Back to Panels
      </button>

      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex min-w-0 flex-wrap items-center gap-2">
            <h1 className="break-words text-lg font-semibold text-ink-900">{panel.name}</h1>
            <span className="break-all rounded-full bg-slate-100 px-2 py-0.5 font-mono text-xs text-ink-500">{panel.energy_dna_id}</span>
          </div>
          <p className="text-sm text-ink-500">{[panel.serial_number, panel.manufacturer, panel.model].filter(Boolean).join(' · ')}</p>
        </div>
        <div className="flex items-center gap-2 text-xs text-ink-500">
          {connected ? <Wifi size={14} className="text-good-600" /> : <WifiOff size={14} className="text-ink-300" />}
          {connected ? 'WebSocket connected' : 'WebSocket disconnected'}
        </div>
      </div>

      <div className="flex gap-1 overflow-x-auto border-b border-line">
        {TABS.map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={`whitespace-nowrap border-b-2 px-3.5 py-2.5 text-sm font-medium transition-colors ${
              tab === t ? 'border-solar-500 text-ink-900' : 'border-transparent text-ink-500 hover:text-ink-900'
            }`}
          >
            {t}
          </button>
        ))}
      </div>

      <div className={flash ? 'flash-update rounded-lg' : ''}>
        {tab === 'Overview' && <OverviewTab panel={panel} dna={dna} predictions={predictions} />}
        {tab === 'Monitoring' && <LiveMonitoringTab dna={dna} readings={readings} />}
        {tab === 'Energy DNA' && <EnergyDNATab panel={panel} dna={dna} />}
        {tab === 'AI Insights' && <AIInsightsTab predictions={predictions} />}
        {tab === 'Digital Twin' && <DigitalTwinTab panel={panel} dna={dna} predictions={predictions} maintenance={maintenance} readings={readings} timeline={timeline} />}
        {tab === 'Maintenance' && <MaintenanceTab panel={panel} maintenance={maintenance} onChanged={loadAll} pushToast={push} />}
        {tab === 'History' && <HistoryTab timeline={timeline} />}
      </div>
    </div>
  )
}

// ---------------------------------------------------------------- Overview
function OverviewTab({ panel, dna, predictions }) {
  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
      <div className="rounded-lg border border-line bg-white p-5 shadow-card lg:col-span-2">
        <h2 className="mb-4 text-sm font-semibold text-ink-900">Latest reading</h2>
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          <Metric icon={Zap} label="Voltage" value={dna?.last_voltage} unit="V" />
          <Metric icon={Activity} label="Current" value={dna?.last_current} unit="A" />
          <Metric icon={Gauge} label="Power" value={dna?.last_power} unit="W" />
          <Metric icon={Thermometer} label="Temperature" value={dna?.last_temperature} unit="°C" />
          <Metric icon={Sun} label="Irradiance" value={dna?.last_irradiance} unit="W/m²" />
          <Metric icon={Activity} label="Efficiency" value={dna?.last_efficiency != null ? (dna.last_efficiency * 100).toFixed(0) : null} unit="%" />
        </div>
        <div className="mt-4 flex items-center justify-between border-t border-line pt-3 text-xs text-ink-500">
          <span>Last reading: {dna?.last_reading_at ? new Date(dna.last_reading_at).toLocaleString() : 'No data yet'}</span>
          <DataSourceBadge source={dna?.last_data_source} />
        </div>
      </div>

      <div className="flex flex-col items-center justify-center rounded-lg border border-line bg-white p-5 shadow-card">
        <div className="mb-2 flex w-full items-center justify-between">
          <h2 className="text-sm font-semibold text-ink-900">Calculated Health Index</h2>
          <span className="rounded-full bg-volt-500/10 px-2 py-0.5 text-[10px] font-medium text-volt-600">Formula-based</span>
        </div>
        <HealthGauge score={dna?.health_score} />
        {predictions?.fault && predictions.fault.fault_class !== 'Normal' && (
          <p className="mt-2 text-center text-xs text-warn-600">
            Fault predicted: <strong>{predictions.fault.fault_class}</strong>
          </p>
        )}
      </div>

      <div className="rounded-lg border border-line bg-white p-5 shadow-card">
        <h2 className="mb-3 text-sm font-semibold text-ink-900">Identity</h2>
        <dl className="space-y-2 text-sm">
          <Row label="Rated power" value={`${panel.rated_power} W`} />
          <Row label="Type" value={panel.panel_type || '—'} />
          <Row label="Orientation / Tilt" value={`${panel.orientation || '—'} / ${panel.tilt_angle ?? '—'}°`} />
          <Row label="Installed" value={panel.installation_date || '—'} />
          <Row label="Location" value={panel.location || '—'} />
          <Row label="Status" value={panel.status} />
        </dl>
      </div>

      <div className="rounded-lg border border-line bg-white p-5 shadow-card">
        <h2 className="mb-3 text-sm font-semibold text-ink-900">Physical ↔ digital link</h2>
        <div className="flex items-center gap-4">
          <div className="rounded-md border border-line bg-white p-2">
            <QRCode value={`${window.location.origin}/panels/${panel.energy_dna_id}`} size={72} />
          </div>
          <p className="text-xs text-ink-500">Scan to open this panel's page directly (§56). Configure the Raspberry Pi gateway with <code className="rounded bg-slate-100 px-1 font-mono">PANEL_ID={panel.energy_dna_id}</code>.</p>
        </div>
      </div>

      <div className="rounded-lg border border-line bg-white p-5 shadow-card">
        <h2 className="mb-3 text-sm font-semibold text-ink-900">Reports</h2>
        <div className="flex flex-col gap-2">
          <ReportButton icon={FileDown} label="Health report (PDF)" onClick={() => reportService.downloadHealthReport(panel.energy_dna_id)} />
          <ReportButton icon={FileDown} label="Readings export (CSV)" onClick={() => reportService.downloadReadingsCsv(panel.energy_dna_id)} />
        </div>
      </div>
    </div>
  )
}

function ReportButton({ icon: Icon, label, onClick }) {
  const [busy, setBusy] = useState(false)
  return (
    <button
      onClick={async () => { setBusy(true); try { await onClick() } finally { setBusy(false) } }}
      disabled={busy}
      className="flex items-center gap-2 rounded-md border border-line px-3 py-2 text-sm text-ink-900 hover:bg-slate-50 disabled:opacity-60"
    >
      <Icon size={14} /> {busy ? 'Preparing…' : label}
    </button>
  )
}

// ---------------------------------------------------------- Live Monitoring
function LiveMonitoringTab({ dna, readings }) {
  const chartData = useMemo(
    () => [...readings].reverse().map((r) => ({ ...r, t: new Date(r.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }) })),
    [readings],
  )

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-5">
        <Metric icon={Zap} label="Voltage" value={dna?.last_voltage} unit="V" big />
        <Metric icon={Activity} label="Current" value={dna?.last_current} unit="A" big />
        <Metric icon={Gauge} label="Power" value={dna?.last_power} unit="W" big />
        <Metric icon={Thermometer} label="Temperature" value={dna?.last_temperature} unit="°C" big />
        <Metric icon={Sun} label="Irradiance" value={dna?.last_irradiance} unit="W/m²" big />
      </div>
      <div className="flex items-center justify-between rounded-lg border border-line bg-white px-4 py-2.5 text-xs text-ink-500 shadow-card">
        <span>Last update: {dna?.last_reading_at ? new Date(dna.last_reading_at).toLocaleString() : 'No data yet'} — updates live via WebSocket, no refresh needed.</span>
        <DataSourceBadge source={dna?.last_data_source} />
      </div>

      <div className="rounded-lg border border-line bg-white p-4 shadow-card">
        <div className="mb-3 flex flex-wrap items-end justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-ink-900">Recent readings</h2>
            <p className="mt-1 text-xs text-ink-500">Measured power and temperature · separate scales</p>
          </div>
          <span className="rounded-full bg-slate-100 px-2.5 py-1 text-[11px] text-ink-600">{chartData.length} readings</span>
        </div>
        {chartData.length === 0 ? (
          <EmptyState icon={Activity} title="No readings yet" description="Connect the Raspberry Pi gateway or run the simulator to see live data here." />
        ) : (
          <ResponsiveContainer width="100%" height={310}>
            <ComposedChart data={chartData} margin={{ top: 8, right: 12, bottom: 4, left: 0 }}>
              <defs>
                <linearGradient id="panelPowerFill" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#2F82F5" stopOpacity={0.28} />
                  <stop offset="95%" stopColor="#2F82F5" stopOpacity={0.02} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 5" stroke="#E5EAF1" vertical={false} />
              <XAxis dataKey="t" tick={{ fontSize: 10, fill: '#64748B' }} minTickGap={36} axisLine={false} tickLine={false} />
              <YAxis yAxisId="power" tick={{ fontSize: 10, fill: '#64748B' }} width={44} axisLine={false} tickLine={false} />
              <YAxis yAxisId="temperature" orientation="right" tick={{ fontSize: 10, fill: '#64748B' }} width={42} axisLine={false} tickLine={false} tickFormatter={(value) => `${Number(value).toFixed(0)}°`} />
              <Tooltip
                cursor={{ stroke: '#94A3B8', strokeDasharray: '4 4' }}
                contentStyle={{ fontSize: 12, borderRadius: 10, border: '1px solid #DCE3EC', boxShadow: '0 8px 24px rgba(15, 23, 42, .12)' }}
                labelStyle={{ color: '#334155', fontWeight: 600, marginBottom: 4 }}
                formatter={(value, name) => [`${Number(value).toFixed(1)} ${name === 'Power' ? 'W' : '°C'}`, name]}
              />
              <Legend verticalAlign="top" align="right" height={30} iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 11, color: '#475569' }} />
              <Area yAxisId="power" type="monotone" dataKey="power" stroke="#2F82F5" strokeWidth={2.5} fill="url(#panelPowerFill)" dot={false} activeDot={{ r: 5, strokeWidth: 2, stroke: '#fff' }} name="Power" />
              <Line yAxisId="temperature" type="monotone" dataKey="temperature" stroke="#E08A1E" strokeWidth={2.5} dot={false} activeDot={{ r: 5, strokeWidth: 2, stroke: '#fff' }} name="Temperature" />
            </ComposedChart>
          </ResponsiveContainer>
        )}
      </div>
    </div>
  )
}

// ------------------------------------------------------------- Energy DNA
function EnergyDNATab({ panel, dna }) {
  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
      <DnaGroup title="Identity">
        <Row label="Energy DNA ID" value={panel.energy_dna_id} mono />
        <Row label="Serial number" value={panel.serial_number} mono />
        <Row label="Manufacturer" value={panel.manufacturer || '—'} />
        <Row label="Model" value={panel.model || '—'} />
      </DnaGroup>
      <DnaGroup title="Static characteristics">
        <Row label="Rated power" value={`${panel.rated_power} W`} />
        <Row label="Installation date" value={panel.installation_date || '—'} />
        <Row label="Panel type" value={panel.panel_type || '—'} />
        <Row label="Orientation / Tilt" value={`${panel.orientation || '—'} / ${panel.tilt_angle ?? '—'}°`} />
      </DnaGroup>
      <DnaGroup title="Operational">
        <Row label="Voltage" value={dna?.last_voltage != null ? `${dna.last_voltage} V` : '—'} />
        <Row label="Current" value={dna?.last_current != null ? `${dna.last_current} A` : '—'} />
        <Row label="Power" value={dna?.last_power != null ? `${dna.last_power} W` : '—'} />
        <Row label="Efficiency" value={dna?.last_efficiency != null ? `${(dna.last_efficiency * 100).toFixed(1)}%` : '—'} />
      </DnaGroup>
      <DnaGroup title="Lifecycle">
        <Row label="Age" value={dna?.age_days != null ? `${dna.age_days} days` : '—'} />
        <Row label="Maintenance count" value={dna?.maintenance_count ?? 0} />
        <Row label="Fault count" value={dna?.fault_count ?? 0} />
      </DnaGroup>
      <DnaGroup title="AI &amp; Calculated Metrics">
        <Row label="Calculated Health Index" value={dna?.health_score != null ? `${dna.health_score} (${dna.health_category}) · Formula-based` : '—'} />
        <Row label="Fault class" value={dna?.fault_class || '—'} />
        <Row label="RUL" value={dna?.rul_years != null ? `${dna.rul_years} yrs${dna.rul_is_prototype ? ' (prototype)' : ''}` : 'Not available – insufficient lifetime data'} />
        <Row label="Model version" value={dna?.model_version || '—'} mono />
      </DnaGroup>
    </div>
  )
}

function DnaGroup({ title, children }) {
  return (
    <div className="rounded-lg border border-line bg-white p-5 shadow-card">
      <h2 className="mb-3 flex items-center gap-1.5 text-sm font-semibold text-ink-900"><Dna size={14} /> {title}</h2>
      <dl className="space-y-2 text-sm">{children}</dl>
    </div>
  )
}

// ----------------------------------------------------------- AI Insights
function AIInsightsTab({ predictions }) {
  if (!predictions || (!predictions.health && !predictions.fault && !predictions.rul)) {
    return <EmptyState icon={Cpu} title="No predictions yet" description="Predictions are generated automatically once telemetry starts arriving for this panel." />
  }

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {predictions.health && (
          <PredictionCard title="Calculated Health Index (Formula-based)" model={predictions.health.model_version} time={predictions.health.created_at}>
            <div className="flex items-center gap-4">
              <HealthGauge score={predictions.health.health_score} size={90} />
              <XaiFactors explanation={predictions.health.xai_explanation} />
            </div>
          </PredictionCard>
        )}
        {predictions.fault && (
          <PredictionCard title="Fault Prediction" model={predictions.fault.model_version} time={predictions.fault.created_at}>
            <div className="mb-3 flex items-center gap-3">
              <span className={`rounded-full px-3 py-1 text-sm font-semibold ${predictions.fault.fault_class === 'Normal' ? 'bg-good-500/10 text-good-600' : 'bg-warn-500/10 text-warn-600'}`}>
                {predictions.fault.fault_class}
              </span>
              <span className="font-mono text-sm text-ink-500">{(predictions.fault.probability * 100).toFixed(0)}% confidence · {predictions.fault.severity} severity</span>
            </div>
            <XaiFactors explanation={predictions.fault.xai_explanation} />
          </PredictionCard>
        )}
      </div>

      {predictions.rul ? (
        <div className="rounded-lg border border-line bg-white p-5 shadow-card">
          <div className="mb-2 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-ink-900">Remaining Useful Life</h2>
            <span className="font-mono text-xs text-ink-500">model {predictions.rul.model_version}</span>
          </div>
          <div className="flex items-baseline gap-2">
            <span className="font-mono text-3xl font-semibold text-ink-900">{predictions.rul.rul_years}</span>
            <span className="text-sm text-ink-500">years</span>
          </div>
          {predictions.rul.is_prototype && (
            <div className="mt-3 rounded-md border border-solar-500/30 bg-solar-500/5 px-3 py-2.5 text-xs text-ink-700">
              <strong className="text-solar-700">Prototype RUL Estimation.</strong> {predictions.rul.methodology_note}
            </div>
          )}
        </div>
      ) : (
        <div className="rounded-lg border border-line bg-white p-5 shadow-card">
          <div className="mb-2 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-ink-900">Remaining Useful Life (RUL)</h2>
            <span className="rounded-full bg-slate-200 px-2.5 py-0.5 text-xs font-medium text-ink-600">Unavailable · Not validated</span>
          </div>
          <p className="text-sm text-ink-600">Not available – insufficient lifetime data</p>
          <p className="mt-1 text-xs text-ink-500">
            RUL prediction is not claimed because the field dataset does not contain remaining-life labels or multi-year degradation history.
          </p>
        </div>
      )}
    </div>
  )
}

function PredictionCard({ title, model, time, children }) {
  return (
    <div className="rounded-lg border border-line bg-white p-5 shadow-card">
      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-sm font-semibold text-ink-900">{title}</h2>
        <span className="font-mono text-[11px] text-ink-500">{model} · {new Date(time).toLocaleString()}</span>
      </div>
      {children}
    </div>
  )
}

function XaiFactors({ explanation }) {
  if (!explanation?.top_factors?.length) return <p className="text-xs text-ink-500">No explanation available.</p>
  const data = explanation.top_factors.map((f) => ({ name: f.feature, impact: f.impact }))
  return (
    <div className="flex-1">
      <p className="mb-1 text-[11px] uppercase tracking-wide text-ink-500">
        Top factors ({explanation.method === 'shap' ? 'SHAP' : explanation.method === 'formula' ? 'Formula-based' : 'permutation-based'})
      </p>
      <ResponsiveContainer width="100%" height={160}>
        <BarChart data={data} layout="vertical" margin={{ top: 4, left: 8, right: 16, bottom: 4 }}>
          <CartesianGrid strokeDasharray="3 5" stroke="#E5EAF1" horizontal={false} />
          <XAxis type="number" tick={{ fontSize: 9, fill: '#64748B' }} axisLine={false} tickLine={false} />
          <YAxis type="category" dataKey="name" width={100} tick={{ fontSize: 10, fill: '#475569' }} axisLine={false} tickLine={false} />
          <ReferenceLine x={0} stroke="#94A3B8" />
          <Tooltip
            cursor={{ fill: '#F1F5F9' }}
            contentStyle={{ fontSize: 11, borderRadius: 10, border: '1px solid #DCE3EC', boxShadow: '0 8px 24px rgba(15, 23, 42, .12)' }}
            formatter={(value) => [Number(value).toFixed(3), 'Impact']}
          />
          <Bar dataKey="impact" radius={[0, 5, 5, 0]} barSize={14}>
            {data.map((d, i) => <Cell key={i} fill={d.impact >= 0 ? '#3AAE6E' : '#E0384B'} />)}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

// ---------------------------------------------------------- Digital Twin
function DigitalTwinTab({ panel, dna, predictions, maintenance, readings, timeline }) {
  const openMaint = maintenance.filter((m) => m.status === 'OPEN' || m.status === 'IN_PROGRESS')
  return (
    <div className="space-y-4">
      <div className="rounded-lg border border-solar-500/30 bg-solar-500/5 px-4 py-3 text-xs text-ink-700">
        This data-backed digital twin reflects recorded telemetry and its source, trained-model predictions,
        and maintenance records for <strong>{panel.energy_dna_id}</strong>. It updates when the backend
        receives monitoring data; it is not a physical simulation.
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-4">
        <TwinPanel title="Identity">
          <Row label="Panel" value={panel.name} />
          <Row label="Energy DNA" value={panel.energy_dna_id} mono />
          <Row label="Status" value={panel.status} />
        </TwinPanel>
        <TwinPanel title="Current state">
          <Row label="Power" value={dna?.last_power != null ? `${dna.last_power} W` : '—'} />
          <Row label="Temp" value={dna?.last_temperature != null ? `${dna.last_temperature} °C` : '—'} />
          <Row label="Source" value={<DataSourceBadge source={dna?.last_data_source} />} />
        </TwinPanel>
        <TwinPanel title="AI state">
          <Row label="Health" value={dna?.health_score != null ? `${dna.health_score} (${dna.health_category})` : '—'} />
          <Row label="Fault" value={predictions?.fault?.fault_class || '—'} />
          <Row label="RUL" value={dna?.rul_years != null ? `${dna.rul_years} yrs` : '—'} />
        </TwinPanel>
        <TwinPanel title="Maintenance state">
          <Row label="Open items" value={openMaint.length} />
          <Row label="Total records" value={maintenance.length} />
          <Row label="Fault count" value={dna?.fault_count ?? 0} />
        </TwinPanel>
      </div>

      <DigitalTwinVisualization
        panel={panel}
        dna={dna}
        readings={readings}
        timeline={timeline}
      />

      {openMaint.length > 0 && (
        <div className="rounded-lg border border-line bg-white p-4 shadow-card">
          <h2 className="mb-2 flex items-center gap-1.5 text-sm font-semibold text-ink-900"><Wrench size={14} /> Active recommendations</h2>
          <ul className="space-y-2">
            {openMaint.map((m) => (
              <li key={m.id} className="flex flex-wrap items-start justify-between gap-2 rounded-md border border-line px-3 py-2 text-sm">
                <span className="min-w-0 flex-1 break-words">{m.issue} — <span className="text-ink-500">{m.recommendation}</span></span>
                <span className="shrink-0"><PriorityBadge priority={m.priority} /></span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}

function TwinPanel({ title, children }) {
  return (
    <div className="rounded-lg border border-line bg-white p-4 shadow-card">
      <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-ink-500">{title}</h3>
      <dl className="space-y-1.5 text-sm">{children}</dl>
    </div>
  )
}

// ----------------------------------------------------------- Maintenance
function MaintenanceTab({ panel, maintenance, onChanged, pushToast }) {
  const [showForm, setShowForm] = useState(false)
  return (
    <div className="space-y-4">
      <div className="flex justify-end">
        <button onClick={() => setShowForm((v) => !v)} className="flex items-center gap-1.5 rounded-md bg-navy-900 px-3.5 py-2 text-sm font-medium text-white hover:bg-navy-800">
          <Plus size={14} /> Add Record
        </button>
      </div>

      {showForm && (
        <MaintenanceForm
          panelId={panel.id}
          onDone={() => { setShowForm(false); onChanged() }}
          pushToast={pushToast}
        />
      )}

      {maintenance.length === 0 ? (
        <EmptyState icon={Wrench} title="No maintenance records" description="Records generated automatically by the AI recommendation engine, or added manually, will appear here." />
      ) : (
        <div className="overflow-x-auto rounded-lg border border-line bg-white shadow-card">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-line text-left text-xs uppercase tracking-wide text-ink-500">
                <th className="px-4 py-3 font-medium">Issue</th>
                <th className="px-4 py-3 font-medium">Recommendation</th>
                <th className="px-4 py-3 font-medium">Priority</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 font-medium">Technician</th>
                <th className="px-4 py-3 font-medium">Date</th>
                <th className="px-4 py-3" />
              </tr>
            </thead>
            <tbody>
              {maintenance.map((m) => (
                <MaintenanceRow key={m.id} record={m} onChanged={onChanged} pushToast={pushToast} />
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

function MaintenanceForm({ panelId, onDone, pushToast }) {
  const [issue, setIssue] = useState('')
  const [recommendation, setRecommendation] = useState('')
  const [priority, setPriority] = useState('MEDIUM')
  const [technician, setTechnician] = useState('')
  const [saving, setSaving] = useState(false)

  async function submit(e) {
    e.preventDefault()
    setSaving(true)
    try {
      await maintenanceService.create({ panel_id: panelId, issue, recommendation, priority, technician: technician || undefined })
      pushToast('Maintenance record added', 'success')
      onDone()
    } catch (err) {
      pushToast(err.response?.data?.detail || 'Could not add the record.', 'error')
    } finally {
      setSaving(false)
    }
  }

  return (
    <form onSubmit={submit} className="grid grid-cols-1 gap-3 rounded-lg border border-line bg-white p-4 shadow-card sm:grid-cols-2">
      <input required value={issue} onChange={(e) => setIssue(e.target.value)} placeholder="Issue" className="rounded-md border border-line px-3 py-2 text-sm outline-none focus:border-volt-500" />
      <input required value={recommendation} onChange={(e) => setRecommendation(e.target.value)} placeholder="Recommended action" className="rounded-md border border-line px-3 py-2 text-sm outline-none focus:border-volt-500" />
      <select value={priority} onChange={(e) => setPriority(e.target.value)} className="rounded-md border border-line px-3 py-2 text-sm outline-none focus:border-volt-500">
        <option value="LOW">Low</option><option value="MEDIUM">Medium</option><option value="HIGH">High</option><option value="CRITICAL">Critical</option>
      </select>
      <input value={technician} onChange={(e) => setTechnician(e.target.value)} placeholder="Technician (optional)" className="rounded-md border border-line px-3 py-2 text-sm outline-none focus:border-volt-500" />
      <button type="submit" disabled={saving} className="sm:col-span-2 rounded-md bg-navy-900 py-2 text-sm font-medium text-white hover:bg-navy-800 disabled:opacity-60">
        {saving ? 'Saving…' : 'Save Record'}
      </button>
    </form>
  )
}

function MaintenanceRow({ record, onChanged, pushToast }) {
  const [updating, setUpdating] = useState(false)
  async function markResolved() {
    setUpdating(true)
    try {
      await maintenanceService.update(record.id, { status: 'RESOLVED' })
      pushToast('Marked as resolved', 'success')
      onChanged()
    } catch {
      pushToast('Could not update the record.', 'error')
    } finally {
      setUpdating(false)
    }
  }
  return (
    <tr className="border-b border-line last:border-0">
      <td className="px-4 py-3 font-medium text-ink-900">{record.issue}</td>
      <td className="px-4 py-3 text-ink-500">{record.recommendation}</td>
      <td className="px-4 py-3"><PriorityBadge priority={record.priority} /></td>
      <td className="px-4 py-3 text-ink-500">{record.status}</td>
      <td className="px-4 py-3 text-ink-500">{record.technician || '—'}</td>
      <td className="px-4 py-3 text-ink-500">{new Date(record.generated_at).toLocaleDateString()}</td>
      <td className="px-4 py-3 text-right">
        {record.status !== 'RESOLVED' && record.status !== 'CANCELLED' && (
          <button onClick={markResolved} disabled={updating} className="flex items-center gap-1 text-xs font-medium text-good-600 hover:underline disabled:opacity-50">
            <CheckCircle2 size={13} /> Resolve
          </button>
        )}
      </td>
    </tr>
  )
}

function PriorityBadge({ priority }) {
  const styles = { LOW: 'bg-slate-100 text-ink-500', MEDIUM: 'bg-volt-500/10 text-volt-600', HIGH: 'bg-warn-500/10 text-warn-600', CRITICAL: 'bg-crit-500/10 text-crit-600' }
  return <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${styles[priority] || ''}`}>{priority}</span>
}

// -------------------------------------------------------------- History
function HistoryTab({ timeline }) {
  if (timeline.length === 0) {
    return <EmptyState icon={Clock} title="No history yet" description="Installation, faults, maintenance, and predictions will appear here as they happen." />
  }
  const ICONS = { INSTALLATION: Zap, FAULT: AlertTriangle, MAINTENANCE: Wrench, PREDICTION: Cpu }
  return (
    <ol className="relative space-y-5 border-l border-line pl-6">
      {timeline.map((e, i) => {
        const Icon = ICONS[e.event_type] || Clock
        return (
          <li key={i} className="relative">
            <span className="absolute -left-[29px] flex h-6 w-6 items-center justify-center rounded-full border border-line bg-white">
              <Icon size={12} className="text-ink-500" />
            </span>
            <p className="text-sm font-medium text-ink-900">{e.title}</p>
            {e.detail && <p className="text-sm text-ink-500">{e.detail}</p>}
            <p className="mt-0.5 text-xs text-ink-300">{new Date(e.timestamp).toLocaleString()}</p>
          </li>
        )
      })}
    </ol>
  )
}

// -------------------------------------------------------------- shared bits
function Metric({ icon: Icon, label, value, unit, big }) {
  return (
    <div>
      <div className="mb-1 flex items-center gap-1.5 text-xs text-ink-500"><Icon size={13} /> {label}</div>
      <div className={`font-mono font-semibold text-ink-900 ${big ? 'text-xl' : 'text-base'}`}>
        {value != null ? value : '—'} {value != null && <span className="text-xs font-normal text-ink-500">{unit}</span>}
      </div>
    </div>
  )
}

function Row({ label, value, mono }) {
  return (
    <div className="flex flex-wrap items-start justify-between gap-x-3 gap-y-1">
      <dt className="min-w-0 text-ink-500">{label}</dt>
      <dd className={`min-w-0 break-words text-right text-ink-900 ${mono ? 'font-mono text-xs' : ''}`}>{value}</dd>
    </div>
  )
}
