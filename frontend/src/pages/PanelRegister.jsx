import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'
import panelService from '../services/panelService'
import { useToast } from '../components/Toast'

const EMPTY = {
  name: '', serial_number: '', manufacturer: '', model: '', panel_type: 'Monocrystalline',
  rated_power: '', installation_date: '', location: '', latitude: '', longitude: '',
  orientation: 'South', tilt_angle: '', expected_lifetime: 25,
}

export default function PanelRegister() {
  const navigate = useNavigate()
  const { push } = useToast()
  const [form, setForm] = useState(EMPTY)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState(null)

  function set(field, value) {
    setForm((f) => ({ ...f, [field]: value }))
  }

  async function handleSubmit(e) {
    e.preventDefault()
    setSubmitting(true)
    setError(null)
    try {
      const payload = {
        ...form,
        rated_power: Number(form.rated_power),
        latitude: form.latitude === '' ? null : Number(form.latitude),
        longitude: form.longitude === '' ? null : Number(form.longitude),
        tilt_angle: form.tilt_angle === '' ? null : Number(form.tilt_angle),
        expected_lifetime: form.expected_lifetime === '' ? null : Number(form.expected_lifetime),
        installation_date: form.installation_date || null,
      }
      const panel = await panelService.register(payload)
      push(`Panel registered — Energy DNA ID ${panel.energy_dna_id}`, 'success')
      navigate(`/panels/${panel.energy_dna_id}`)
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not register the panel. Check the fields and try again.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="mx-auto max-w-2xl space-y-4">
      <button onClick={() => navigate(-1)} className="flex items-center gap-1.5 text-sm text-ink-500 hover:text-ink-900">
        <ArrowLeft size={15} /> Back
      </button>

      <div>
        <h1 className="text-lg font-semibold text-ink-900">Register Solar Panel</h1>
        <p className="text-sm text-ink-500">A unique Energy DNA ID is generated automatically on save.</p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-5 rounded-lg border border-line bg-white p-6 shadow-card">
        {error && <div className="rounded-md border border-crit-500/30 bg-crit-500/5 px-3 py-2 text-sm text-crit-600">{error}</div>}

        <Section title="Identity">
          <Field label="Panel name" required>
            <Input value={form.name} onChange={(v) => set('name', v)} required placeholder="Rooftop Panel A1" />
          </Field>
          <Field label="Serial number" required>
            <Input value={form.serial_number} onChange={(v) => set('serial_number', v)} required placeholder="SP-2026-001" />
          </Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Manufacturer"><Input value={form.manufacturer} onChange={(v) => set('manufacturer', v)} /></Field>
            <Field label="Model"><Input value={form.model} onChange={(v) => set('model', v)} /></Field>
          </div>
        </Section>

        <Section title="Static characteristics">
          <div className="grid grid-cols-2 gap-3">
            <Field label="Panel type">
              <Select value={form.panel_type} onChange={(v) => set('panel_type', v)} options={['Monocrystalline', 'Polycrystalline', 'Thin-film']} />
            </Field>
            <Field label="Rated power (W)" required>
              <Input type="number" min="1" value={form.rated_power} onChange={(v) => set('rated_power', v)} required />
            </Field>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Orientation">
              <Select value={form.orientation} onChange={(v) => set('orientation', v)} options={['North', 'South', 'East', 'West']} />
            </Field>
            <Field label="Tilt angle (°)"><Input type="number" value={form.tilt_angle} onChange={(v) => set('tilt_angle', v)} /></Field>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Installation date"><Input type="date" value={form.installation_date} onChange={(v) => set('installation_date', v)} /></Field>
            <Field label="Expected lifetime (years)"><Input type="number" value={form.expected_lifetime} onChange={(v) => set('expected_lifetime', v)} /></Field>
          </div>
        </Section>

        <Section title="Location">
          <Field label="Location / site name"><Input value={form.location} onChange={(v) => set('location', v)} placeholder="Chennai, IN" /></Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Latitude"><Input type="number" step="any" value={form.latitude} onChange={(v) => set('latitude', v)} /></Field>
            <Field label="Longitude"><Input type="number" step="any" value={form.longitude} onChange={(v) => set('longitude', v)} /></Field>
          </div>
        </Section>

        <button
          type="submit"
          disabled={submitting}
          className="w-full rounded-md bg-navy-900 py-2.5 text-sm font-semibold text-white hover:bg-navy-800 disabled:opacity-60"
        >
          {submitting ? 'Registering…' : 'Register Panel'}
        </button>
      </form>
    </div>
  )
}

function Section({ title, children }) {
  return (
    <div className="space-y-3">
      <h2 className="text-xs font-semibold uppercase tracking-wide text-ink-500">{title}</h2>
      {children}
    </div>
  )
}

function Field({ label, required, children }) {
  return (
    <div>
      <label className="mb-1 block text-sm text-ink-900">
        {label} {required && <span className="text-crit-500">*</span>}
      </label>
      {children}
    </div>
  )
}

function Input({ value, onChange, ...rest }) {
  return (
    <input
      value={value}
      onChange={(e) => onChange(e.target.value)}
      className="w-full rounded-md border border-line bg-white px-3 py-2 text-sm outline-none focus:border-volt-500"
      {...rest}
    />
  )
}

function Select({ value, onChange, options }) {
  return (
    <select
      value={value}
      onChange={(e) => onChange(e.target.value)}
      className="w-full rounded-md border border-line bg-white px-3 py-2 text-sm outline-none focus:border-volt-500"
    >
      {options.map((o) => <option key={o} value={o}>{o}</option>)}
    </select>
  )
}
