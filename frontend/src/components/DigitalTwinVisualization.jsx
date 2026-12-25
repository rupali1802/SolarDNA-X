import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  Activity, AlertTriangle, CheckCircle2, CircleHelp, Gauge, Sun, Thermometer, Zap,
} from 'lucide-react'
import {
  Area, CartesianGrid, ComposedChart, Legend, Line, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'

import DataSourceBadge from './DataSourceBadge'
import EmptyState from './EmptyState'
import energyDNAService from '../services/energyDNAService'
import panelService from '../services/panelService'
import telemetryService from '../services/telemetryService'
import usePanelWebSocket from '../hooks/useWebSocket'

const STRINGS = ['PV-STRING-S1', 'PV-STRING-S2']

const FAULT_STYLES = {
  Normal: {
    className: 'border-good-500/40 bg-good-500/5 text-good-600',
    marker: 'bg-good-500',
    Icon: CheckCircle2,
  },
  Degradation: {
    className: 'border-volt-500/40 bg-volt-500/5 text-volt-600',
    marker: 'bg-volt-500',
    Icon: Activity,
  },
  'Open Circuit': {
    className: 'border-crit-500/40 bg-crit-500/5 text-crit-600',
    marker: 'bg-crit-500',
    Icon: Zap,
  },
  Shading: {
    className: 'border-sky-500/40 bg-sky-500/5 text-sky-700',
    marker: 'bg-sky-500',
    Icon: Sun,
  },
  'Short Circuit': {
    className: 'border-purple-500/40 bg-purple-500/5 text-purple-700',
    marker: 'bg-purple-500',
    Icon: AlertTriangle,
  },
}

function findStringAsset(assets, tag) {
  const expected = tag.toUpperCase()
  return assets.find((asset) =>
    asset.energy_dna_id?.toUpperCase() === expected || asset.name?.trim().toUpperCase() === expected,
  ) || null
}

function formatValue(value, unit, digits = 1) {
  return value == null ? '—' : `${Number(value).toFixed(digits)} ${unit}`
}

function faultStyle(faultClass) {
  return FAULT_STYLES[faultClass] || {
    className: 'border-slate-300 bg-slate-50 text-ink-500',
    marker: 'bg-slate-400',
    Icon: CircleHelp,
  }
}

function StringNode({ tag, asset, selected, onSelect, onLiveUpdate }) {
  const { lastMessage, connected } = usePanelWebSocket(asset?.energy_dna_id || null)

  useEffect(() => {
    if (lastMessage?.type === 'panel_update' && lastMessage.panel_id === asset?.energy_dna_id) {
      onLiveUpdate(lastMessage)
    }
  }, [asset?.energy_dna_id, lastMessage, onLiveUpdate])

  const faultClass = asset?.fault_class || null
  const style = faultStyle(faultClass)
  const StatusIcon = style.Icon
  const hasTelemetry = Boolean(asset?.last_reading_at)

  return (
    <button
      type="button"
      onClick={onSelect}
      aria-pressed={selected}
      className={`rounded-lg border-2 p-4 text-left shadow-card transition hover:shadow-lg focus:outline-none focus:ring-2 focus:ring-solar-500 ${
        selected ? 'border-solar-500 bg-solar-500/5' : 'border-line bg-white'
      }`}
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <p className="font-mono text-sm font-semibold text-ink-900">{tag}</p>
          <p className="mt-1 break-words text-xs text-ink-500">
            {asset ? `${asset.name || asset.energy_dna_id} · ${asset.energy_dna_id}` : 'No registered panel mapped to this string'}
          </p>
        </div>
        <span className={`flex max-w-full items-center gap-1.5 rounded-full border px-2 py-1 text-[11px] font-medium ${style.className}`}>
          <span className={`h-2 w-2 rounded-full ${style.marker}`} />
          {asset
            ? `Operating: ${faultClass || (hasTelemetry ? 'Unclassified' : 'No readings')}`
            : 'Not registered'}
        </span>
      </div>

      <div className="mt-4 flex items-center gap-3">
        <div className={`flex h-12 w-14 items-center justify-center rounded-md border ${asset ? style.className : 'border-line bg-slate-50 text-ink-300'}`}>
          <StatusIcon size={22} />
        </div>
        <div className="grid flex-1 grid-cols-2 gap-3">
          <div>
            <p className="text-[10px] uppercase tracking-wide text-ink-500">Health Index</p>
            <p className="mt-0.5 font-mono text-sm font-semibold text-ink-900">
              {asset?.health_score != null ? `${asset.health_score} / 100` : '—'}
            </p>
          </div>
          <div>
            <p className="text-[10px] uppercase tracking-wide text-ink-500">Power</p>
            <p className="mt-0.5 font-mono text-sm font-semibold text-ink-900">{formatValue(asset?.last_power, 'W')}</p>
          </div>
        </div>
      </div>

      <div className="mt-3 flex items-center justify-between border-t border-line pt-2 text-[11px] text-ink-500">
        <span>{asset?.status ? `Asset ${asset.status}` : hasTelemetry ? 'Telemetry recorded' : 'No telemetry recorded'}</span>
        {asset && <span>{connected ? 'WebSocket connected' : 'Waiting for updates'}</span>}
      </div>
    </button>
  )
}

export default function DigitalTwinVisualization({ panel, dna, readings, timeline }) {
  const [registrations, setRegistrations] = useState([])
  const [loadError, setLoadError] = useState(null)
  const [selectedKey, setSelectedKey] = useState(panel.energy_dna_id)
  const [selectedReadings, setSelectedReadings] = useState(readings)
  const [selectedTimeline, setSelectedTimeline] = useState(timeline)
  const [detailError, setDetailError] = useState(null)
  const [liveById, setLiveById] = useState({})

  useEffect(() => {
    let active = true
    Promise.all([
      panelService.list({ page_size: 1000 }),
      energyDNAService.list(),
    ]).then(([panelResult, snapshots]) => {
      if (!active) return
      const byId = new Map(snapshots.map((snapshot) => [snapshot.energy_dna_id, snapshot]))
      setRegistrations((panelResult.items || []).map((registered) => ({
        ...byId.get(registered.energy_dna_id),
        ...registered,
        panel_id: registered.id,
        energy_dna_id: registered.energy_dna_id,
      })))
      setLoadError(null)
    }).catch((error) => {
      if (active) setLoadError(error.response?.data?.detail || 'Could not load registered PV strings.')
    })
    return () => { active = false }
  }, [])

  useEffect(() => {
    setSelectedKey(panel.energy_dna_id)
  }, [panel.energy_dna_id])

  useEffect(() => {
    if (selectedKey !== panel.energy_dna_id) return
    setSelectedReadings(readings)
    setSelectedTimeline(timeline)
  }, [dna, panel.energy_dna_id, readings, selectedKey, timeline])

  const currentAsset = useMemo(() => ({
    ...dna,
    ...panel,
    energy_dna_id: panel.energy_dna_id,
    name: panel.name,
    panel_id: panel.id,
    health_score: dna?.health_score,
    health_category: dna?.health_category,
    fault_class: dna?.fault_class,
    fault_probability: dna?.fault_probability,
    last_voltage: dna?.last_voltage,
    last_current: dna?.last_current,
    last_power: dna?.last_power,
    last_temperature: dna?.last_temperature,
    last_irradiance: dna?.last_irradiance,
    last_efficiency: dna?.last_efficiency,
    last_reading_at: dna?.last_reading_at,
    last_data_source: dna?.last_data_source,
  }), [dna, panel])

  const stringAssets = useMemo(() => STRINGS.map((tag) => {
    const registered = findStringAsset(registrations, tag)
    const asset = registered || (currentAsset.energy_dna_id?.toUpperCase() === tag.toUpperCase()
      || currentAsset.name?.trim().toUpperCase() === tag.toUpperCase() ? currentAsset : null)
    return { tag, asset: asset ? { ...asset, ...liveById[asset.energy_dna_id] } : null }
  }), [currentAsset, liveById, registrations])

  const isCurrentInStrings = stringAssets.some(({ asset }) => asset?.energy_dna_id === panel.energy_dna_id)
  const currentDisplayAsset = isCurrentInStrings
    ? null
    : { ...currentAsset, ...liveById[currentAsset.energy_dna_id] }
  const selectedUnit = [
    ...stringAssets.map(({ tag, asset }) => asset ? { ...asset, displayTag: tag } : null),
    ...(currentDisplayAsset ? [{ ...currentDisplayAsset, displayTag: currentDisplayAsset.name || currentDisplayAsset.energy_dna_id }] : []),
  ].find((asset) => asset && (asset.energy_dna_id === selectedKey || asset.displayTag === selectedKey))
  const selectedTitle = selectedUnit?.displayTag || selectedKey

  useEffect(() => {
    if (!selectedKey || selectedKey === panel.energy_dna_id) {
      setDetailError(null)
      return
    }
    const selectedAsset = registrations.find((asset) => asset.energy_dna_id === selectedKey)
    if (!selectedAsset) {
      setSelectedReadings([])
      setSelectedTimeline([])
      setDetailError(null)
      return
    }
    let active = true
    setDetailError(null)
    Promise.all([
      telemetryService.recent(selectedKey, 100),
      energyDNAService.timeline(selectedKey),
    ]).then(([recent, history]) => {
      if (!active) return
      setSelectedReadings(recent)
      setSelectedTimeline(history.events || [])
    }).catch((error) => {
      if (active) setDetailError(error.response?.data?.detail || 'Could not load this string’s sensor and fault history.')
    })
    return () => { active = false }
  }, [panel.energy_dna_id, registrations, selectedKey])

  const onLiveUpdate = useCallback((message) => {
    const update = {
      last_voltage: message.voltage,
      last_current: message.current,
      last_power: message.power,
      last_temperature: message.temperature,
      last_irradiance: message.irradiance,
      last_efficiency: message.efficiency,
      last_data_source: message.data_source,
      last_reading_at: message.last_reading_at,
      health_score: message.health_score,
      health_category: message.health_category,
      fault_class: message.fault_class,
      fault_probability: message.fault_probability,
    }
    setLiveById((previous) => ({
      ...previous,
      [message.panel_id]: update,
    }))
    if (selectedKey !== message.panel_id) return

    if (message.last_reading_at) {
      const newReading = {
        timestamp: message.last_reading_at,
        voltage: message.voltage,
        current: message.current,
        power: message.power,
        temperature: message.temperature,
        irradiance: message.irradiance,
        source: message.data_source,
      }
      setSelectedReadings((previous) => [
        newReading,
        ...previous.filter((reading) => reading.timestamp !== newReading.timestamp),
      ].slice(0, 100))
    }
    energyDNAService.timeline(message.panel_id)
      .then((history) => setSelectedTimeline(history.events || []))
      .catch((error) => setDetailError(error.response?.data?.detail || 'Could not refresh fault history.'))
  }, [selectedKey])

  const trend = useMemo(() => [...selectedReadings].reverse().map((reading) => ({
    ...reading,
    time: new Date(reading.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }),
  })), [selectedReadings])
  const trendSummary = useMemo(() => {
    const powerValues = selectedReadings.map((reading) => reading.power).filter(Number.isFinite)
    const temperatureValues = selectedReadings.map((reading) => reading.temperature).filter(Number.isFinite)
    return {
      latestPower: powerValues[0],
      averagePower: powerValues.length ? powerValues.reduce((sum, value) => sum + value, 0) / powerValues.length : null,
      averageTemperature: temperatureValues.length
        ? temperatureValues.reduce((sum, value) => sum + value, 0) / temperatureValues.length
        : null,
    }
  }, [selectedReadings])

  const latestReading = selectedReadings[0]
  const selectedFault = selectedUnit?.fault_class || 'Unclassified'
  const selectedStatus = selectedUnit?.status || (selectedUnit?.last_reading_at ? 'MONITORING' : 'NO_DATA')
  const faultHistory = selectedTimeline.filter((event) => event.event_type === 'FAULT').slice(0, 5)

  return (
    <section className="space-y-4" aria-labelledby="pv-twin-title">
      <div className="rounded-lg border border-solar-500/30 bg-solar-500/5 px-4 py-3 text-xs text-ink-700">
        Data-backed system view from registered panels, stored telemetry, and AI predictions. S1/S2 are matched to registered panel IDs or names; unregistered strings and unmeasured module-level details are not inferred. This is not a physical real-time simulation.
      </div>

      {loadError && <p role="alert" className="rounded-md border border-crit-500/30 bg-crit-500/5 px-3 py-2 text-sm text-crit-600">{loadError}</p>}

      <div className="rounded-lg border border-line bg-white p-4 shadow-card">
        <div className="mb-3 flex flex-wrap items-end justify-between gap-2">
          <div>
            <h2 id="pv-twin-title" className="text-sm font-semibold text-ink-900">PV system topology</h2>
            <p className="mt-1 text-xs text-ink-500">Select a registered string or panel to inspect its measurements and history.</p>
          </div>
          <span className="text-[11px] text-ink-500">One data node per registered entity</span>
        </div>

        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          {stringAssets.map(({ tag, asset }) => (
            <StringNode
              key={tag}
              tag={tag}
              asset={asset}
              selected={selectedKey === (asset?.energy_dna_id || tag)}
              onSelect={() => setSelectedKey(asset?.energy_dna_id || tag)}
              onLiveUpdate={onLiveUpdate}
            />
          ))}
          {currentDisplayAsset && (
            <StringNode
              key={currentDisplayAsset.energy_dna_id}
              tag={currentDisplayAsset.name || currentDisplayAsset.energy_dna_id}
              asset={currentDisplayAsset}
              selected={selectedKey === currentDisplayAsset.energy_dna_id}
              onSelect={() => setSelectedKey(currentDisplayAsset.energy_dna_id)}
              onLiveUpdate={onLiveUpdate}
            />
          )}
        </div>

        <div className="mt-4 flex flex-wrap gap-2 border-t border-line pt-3" aria-label="Fault classification legend">
          {Object.entries(FAULT_STYLES).map(([faultClass, style]) => (
            <span key={faultClass} className={`inline-flex items-center gap-1.5 rounded-full border px-2 py-1 text-[11px] ${style.className}`}>
              <span className={`h-2 w-2 rounded-full ${style.marker}`} />
              {faultClass}
            </span>
          ))}
          <span className="inline-flex items-center gap-1.5 rounded-full border border-line bg-slate-50 px-2 py-1 text-[11px] text-ink-500">
            <span className="h-2 w-2 rounded-full bg-slate-400" /> No data / no registration
          </span>
        </div>
      </div>

      {selectedUnit ? (
        <div className="grid grid-cols-1 gap-4 xl:grid-cols-5">
          <div className="space-y-4 xl:col-span-3">
            <div className="rounded-lg border border-line bg-white p-4 shadow-card">
              <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h3 className="text-sm font-semibold text-ink-900">{selectedTitle}</h3>
                  <p className="mt-1 font-mono text-xs text-ink-500">{selectedUnit.energy_dna_id || 'No Energy DNA ID'}</p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs text-ink-600">Asset status: {selectedStatus}</span>
                  <span className={`rounded-full border px-2.5 py-1 text-xs ${faultStyle(selectedFault).className}`}>
                      AI classification: {selectedFault}
                    {selectedUnit.fault_probability != null && ` · ${(selectedUnit.fault_probability * 100).toFixed(0)}%`}
                  </span>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4 sm:grid-cols-3">
                <SensorMetric icon={Zap} label="Voltage" value={selectedUnit.last_voltage ?? latestReading?.voltage} unit="V" />
                <SensorMetric icon={Activity} label="Current" value={selectedUnit.last_current ?? latestReading?.current} unit="A" />
                <SensorMetric icon={Gauge} label="Power" value={selectedUnit.last_power ?? latestReading?.power} unit="W" />
                <SensorMetric icon={Thermometer} label="Temperature" value={selectedUnit.last_temperature ?? latestReading?.temperature} unit="°C" />
                <SensorMetric icon={Sun} label="Irradiance" value={selectedUnit.last_irradiance ?? latestReading?.irradiance} unit="W/m²" />
                <SensorMetric icon={Activity} label="Humidity" value={latestReading?.humidity} unit="%" />
                <div>
                  <p className="text-xs text-ink-500">Calculated Health Index</p>
                  <p className="mt-1 font-mono text-base font-semibold text-ink-900">
                    {selectedUnit.health_score != null ? `${selectedUnit.health_score} / 100` : '—'}
                  </p>
                  <p className="mt-0.5 text-[10px] text-ink-500">Formula-based</p>
                </div>
              </div>

              <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-line pt-3 text-xs text-ink-500">
                <span>Last reading: {selectedUnit.last_reading_at ? new Date(selectedUnit.last_reading_at).toLocaleString() : 'No data recorded'}</span>
                <DataSourceBadge source={selectedUnit.last_data_source || latestReading?.source} />
              </div>
            </div>

            <div className="rounded-lg border border-line bg-white p-4 shadow-card">
              <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h3 className="text-sm font-semibold text-ink-900">Historical performance</h3>
                  <p className="mt-1 text-xs text-ink-500">Measured power and temperature from stored readings</p>
                </div>
                <span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs text-ink-600">
                  Stored trend: {selectedUnit.performance_trend || 'Not available'}
                  {selectedUnit.degradation_trend_pct_per_year != null && ` · ${selectedUnit.degradation_trend_pct_per_year}% / year`}
                </span>
              </div>
              <div className="mb-3 grid grid-cols-3 gap-2">
                <TrendStat label="Latest power" value={trendSummary.latestPower} unit="W" color="text-blue-600" />
                <TrendStat label="Average power" value={trendSummary.averagePower} unit="W" color="text-sky-700" />
                <TrendStat label="Average temp" value={trendSummary.averageTemperature} unit="°C" color="text-orange-600" />
              </div>
              {trend.length < 2 ? (
                <EmptyState icon={Activity} title="Not enough history for a trend" description="At least two stored sensor readings are needed to draw a measured power trend." />
              ) : (
                <ResponsiveContainer width="100%" height={300}>
                  <ComposedChart data={trend} margin={{ top: 8, right: 12, bottom: 4, left: 0 }}>
                    <defs>
                      <linearGradient id="twinPowerFill" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="#2F82F5" stopOpacity={0.28} />
                        <stop offset="95%" stopColor="#2F82F5" stopOpacity={0.02} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 5" stroke="#E5EAF1" vertical={false} />
                    <XAxis dataKey="time" tick={{ fontSize: 10, fill: '#64748B' }} minTickGap={44} axisLine={false} tickLine={false} />
                    <YAxis yAxisId="power" tick={{ fontSize: 10, fill: '#64748B' }} width={46} axisLine={false} tickLine={false} tickFormatter={(value) => `${Number(value).toFixed(0)}`} />
                    <YAxis yAxisId="temperature" orientation="right" tick={{ fontSize: 10, fill: '#64748B' }} width={42} axisLine={false} tickLine={false} tickFormatter={(value) => `${Number(value).toFixed(0)}°`} />
                    <Tooltip
                      cursor={{ stroke: '#94A3B8', strokeDasharray: '4 4' }}
                      contentStyle={{ fontSize: 12, borderRadius: 10, border: '1px solid #DCE3EC', boxShadow: '0 8px 24px rgba(15, 23, 42, .12)' }}
                      labelStyle={{ color: '#334155', fontWeight: 600, marginBottom: 4 }}
                      formatter={(value, name) => [`${Number(value).toFixed(1)} ${name === 'Power' ? 'W' : '°C'}`, name]}
                    />
                    <Legend verticalAlign="top" align="right" height={30} iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 11, color: '#475569' }} />
                    <Area yAxisId="power" type="monotone" dataKey="power" stroke="#2F82F5" strokeWidth={2.5} fill="url(#twinPowerFill)" dot={false} activeDot={{ r: 5, strokeWidth: 2, stroke: '#fff' }} name="Power" connectNulls />
                    <Line yAxisId="temperature" type="monotone" dataKey="temperature" stroke="#E08A1E" strokeWidth={2.5} dot={false} activeDot={{ r: 5, strokeWidth: 2, stroke: '#fff' }} name="Temperature" connectNulls />
                  </ComposedChart>
                </ResponsiveContainer>
              )}
            </div>
          </div>

          <div className="rounded-lg border border-line bg-white p-4 shadow-card xl:col-span-2">
            <div className="mb-3 flex items-center justify-between gap-2">
              <h3 className="text-sm font-semibold text-ink-900">Historical fault information</h3>
              <span className="text-xs text-ink-500">From prediction history</span>
            </div>
            {detailError && <p role="alert" className="mb-3 text-xs text-crit-600">{detailError}</p>}
            {faultHistory.length === 0 ? (
              <p className="rounded-md bg-slate-50 px-3 py-4 text-center text-xs text-ink-500">No non-normal fault predictions in the stored lifecycle history.</p>
            ) : (
              <ol className="space-y-3">
                {faultHistory.map((event, index) => {
                  const faultClass = event.title.replace(/^Fault predicted:\s*/, '')
                  const style = faultStyle(faultClass)
                  const Icon = style.Icon
                  return (
                    <li key={`${event.timestamp}-${index}`} className={`flex gap-3 rounded-md border p-3 ${style.className}`}>
                      <Icon size={15} className="mt-0.5 shrink-0" />
                      <div>
                        <p className="text-sm font-medium">{event.title}</p>
                        {event.detail && <p className="mt-0.5 text-xs opacity-80">{event.detail}</p>}
                        <p className="mt-1 text-[11px] opacity-70">{new Date(event.timestamp).toLocaleString()}</p>
                      </div>
                    </li>
                  )
                })}
              </ol>
            )}
          </div>
        </div>
      ) : (
        <div className="rounded-lg border border-line bg-white p-5 shadow-card">
          <h3 className="text-sm font-semibold text-ink-900">{selectedTitle}</h3>
          <p className="mt-2 text-sm text-ink-500">No registered panel or sensor data is mapped to this string.</p>
        </div>
      )}
    </section>
  )
}

function SensorMetric({ icon: Icon, label, value, unit }) {
  return (
    <div>
      <p className="flex items-center gap-1.5 text-xs text-ink-500"><Icon size={13} />{label}</p>
      <p className="mt-1 font-mono text-base font-semibold text-ink-900">{formatValue(value, unit)}</p>
    </div>
  )
}

function TrendStat({ label, value, unit, color }) {
  return (
    <div className="rounded-md border border-line bg-slate-50/70 px-2.5 py-2">
      <p className="text-[10px] uppercase tracking-wide text-ink-500">{label}</p>
      <p className={`mt-1 font-mono text-sm font-semibold ${color}`}>
        {value != null ? `${Number(value).toFixed(1)} ${unit}` : '—'}
      </p>
    </div>
  )
}
