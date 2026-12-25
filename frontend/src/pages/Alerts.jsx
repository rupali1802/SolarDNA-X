import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Bell, Check, MessageSquare, Send, ShieldAlert, Clock } from 'lucide-react'
import alertService from '../services/alertService'
import { useToast } from '../components/Toast'
import EmptyState from '../components/EmptyState'
import { SkeletonTable } from '../components/LoadingSkeleton'

const LEVEL_STYLES = {
  CRITICAL: 'bg-crit-500/10 text-crit-600 border-crit-500/30',
  WARNING: 'bg-warn-500/10 text-warn-600 border-warn-500/30',
  INFO: 'bg-volt-500/10 text-volt-600 border-volt-500/30',
}

const SMS_STATUS_STYLES = {
  SENT: 'bg-good-500/10 text-good-600 border-good-500/30',
  SIMULATED: 'bg-volt-500/10 text-volt-600 border-volt-500/30',
  SUPPRESSED_COOLDOWN: 'bg-slate-200 text-ink-600 border-slate-300',
  FAILED: 'bg-crit-500/10 text-crit-600 border-crit-500/30',
  SKIPPED_NO_RECIPIENT: 'bg-warn-500/10 text-warn-600 border-warn-500/30',
  SKIPPED_DISABLED: 'bg-slate-100 text-ink-500 border-slate-200',
}

const SMS_STATUS_LABELS = {
  SENT: 'SMS Sent',
  SIMULATED: 'Simulated SMS',
  SUPPRESSED_COOLDOWN: 'Cooldown Suppressed',
  FAILED: 'Delivery Failed',
  SKIPPED_NO_RECIPIENT: 'No Mobile Registered',
  SKIPPED_DISABLED: 'SMS Disabled',
}

export default function Alerts() {
  const { push } = useToast()
  const [alerts, setAlerts] = useState([])
  const [smsLogs, setSmsLogs] = useState([])
  const [smsCounts, setSmsCounts] = useState({})
  const [smsForm, setSmsForm] = useState({
    mobile_number: '',
    registered_accounts: [],
    effective_recipients: [],
    is_enabled: true,
    notify_on_warning: true,
    notify_on_critical: true,
    warning_cooldown_minutes: 30,
    critical_cooldown_minutes: 10,
    active_provider: 'simulation',
    gateway_configured: false,
  })
  const [showAcknowledged, setShowAcknowledged] = useState(false)
  const [loading, setLoading] = useState(true)
  const [savingSms, setSavingSms] = useState(false)
  const [sendingTest, setSendingTest] = useState(false)
  const [error, setError] = useState(null)

  async function load() {
    setLoading(true)
    setError(null)
    try {
      const params = showAcknowledged ? {} : { acknowledged: false }
      const [alertRows, smsResp] = await Promise.all([
        alertService.list(params),
        alertService.getSmsLogs({ limit: 50 }),
      ])
      setAlerts(alertRows)
      setSmsLogs(smsResp.logs || [])
      setSmsCounts(smsResp.counts || {})
      if (smsResp.settings) {
        setSmsForm((prev) => ({ ...prev, ...smsResp.settings }))
      }
    } catch (err) {
      setError(err.response?.data?.detail || 'Could not load alerts.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, [showAcknowledged])

  async function acknowledge(id) {
    try {
      await alertService.acknowledge(id)
      push('Alert acknowledged', 'success')
      load()
    } catch {
      push('Could not acknowledge the alert.', 'error')
    }
  }

  async function saveSmsSettings(e) {
    e.preventDefault()
    setSavingSms(true)
    try {
      const updated = await alertService.updateSmsSettings({
        mobile_number: smsForm.mobile_number,
        is_enabled: smsForm.is_enabled,
        notify_on_warning: smsForm.notify_on_warning,
        notify_on_critical: smsForm.notify_on_critical,
        warning_cooldown_minutes: Number(smsForm.warning_cooldown_minutes),
        critical_cooldown_minutes: Number(smsForm.critical_cooldown_minutes),
      })
      setSmsForm((prev) => ({ ...prev, ...updated }))
      push('SMS alert settings saved', 'success')
      load()
    } catch (err) {
      push(err.response?.data?.detail || 'Could not save SMS settings.', 'error')
    } finally {
      setSavingSms(false)
    }
  }

  async function triggerTestSms() {
    setSendingTest(true)
    try {
      const res = await alertService.sendTestSms({
        mobile_number: smsForm.mobile_number || undefined,
        severity: 'CRITICAL',
      })
      push(`Test SMS status: ${SMS_STATUS_LABELS[res.status] || res.status}`, res.status === 'FAILED' ? 'error' : 'success')
      load()
    } catch (err) {
      push(err.response?.data?.detail || 'Could not send test SMS.', 'error')
    } finally {
      setSendingTest(false)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold text-ink-900">Alerts &amp; SMS Notifications</h1>
          <p className="text-sm text-ink-500">Threshold breaches, predicted faults, and real-time SMS alert delivery with cooldown protection.</p>
        </div>
        <label className="flex items-center gap-2 text-sm text-ink-500">
          <input type="checkbox" checked={showAcknowledged} onChange={(e) => setShowAcknowledged(e.target.checked)} className="accent-volt-500" />
          Show acknowledged alerts
        </label>
      </div>

      {/* SMS Alert Configuration Card */}
      <form onSubmit={saveSmsSettings} className="rounded-lg border border-line bg-white p-4 shadow-card space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <MessageSquare size={16} className="text-volt-600" />
            <div>
              <h2 className="text-sm font-semibold text-ink-900">Real-Time SMS Alert Settings</h2>
              <p className="text-xs text-ink-500">
                Provider: <span className="font-mono font-medium">{smsForm.active_provider}</span>
                {smsForm.gateway_configured
                  ? ' (live cellular SMS gateway configured)'
                  : ' (simulation mode — set TWILIO_*, FAST2SMS_API_KEY, or SMS_WEBHOOK_URL in backend/.env for real phone delivery)'}
              </p>
            </div>
          </div>
          <label className="flex items-center gap-2 text-xs font-medium text-ink-700">
            <input
              type="checkbox"
              checked={smsForm.is_enabled}
              onChange={(e) => setSmsForm((p) => ({ ...p, is_enabled: e.target.checked }))}
              className="accent-volt-500"
            />
            SMS Notifications Enabled
          </label>
        </div>

        <div className="rounded-md border border-line bg-slate-50 px-3 py-2 text-xs text-ink-700 flex flex-wrap items-center justify-between gap-2">
          <div>
            <span className="font-semibold">Registered Account Recipients:</span>{' '}
            {smsForm.registered_accounts?.length ? (
              <span className="font-mono">
                {smsForm.registered_accounts.map((a) => `${a.full_name} (${a.role}: ${a.phone_number})`).join(' · ')}
              </span>
            ) : (
              <span className="text-ink-500">None set on user accounts yet</span>
            )}
          </div>
          <Link to="/admin/users" className="text-volt-600 font-medium hover:underline">
            Edit User / Admin Phone →
          </Link>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div className="sm:col-span-2">
            <label className="mb-1 block text-xs font-medium text-ink-600">Additional / Fallback Mobile Number (optional)</label>
            <input
              type="text"
              value={smsForm.mobile_number}
              onChange={(e) => setSmsForm((p) => ({ ...p, mobile_number: e.target.value }))}
              placeholder="+919876543210"
              className="w-full rounded-md border border-line px-3 py-2 text-sm font-mono outline-none focus:border-volt-500"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-ink-600">Critical Cooldown (mins)</label>
            <input
              type="number"
              min={0}
              max={1440}
              value={smsForm.critical_cooldown_minutes}
              onChange={(e) => setSmsForm((p) => ({ ...p, critical_cooldown_minutes: e.target.value }))}
              className="w-full rounded-md border border-line px-3 py-2 text-sm font-mono outline-none focus:border-volt-500"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-ink-600">Warning Cooldown (mins)</label>
            <input
              type="number"
              min={0}
              max={1440}
              value={smsForm.warning_cooldown_minutes}
              onChange={(e) => setSmsForm((p) => ({ ...p, warning_cooldown_minutes: e.target.value }))}
              className="w-full rounded-md border border-line px-3 py-2 text-sm font-mono outline-none focus:border-volt-500"
            />
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
          <div className="flex flex-wrap items-center gap-4 text-xs text-ink-700">
            <label className="flex items-center gap-1.5">
              <input
                type="checkbox"
                checked={smsForm.notify_on_critical}
                onChange={(e) => setSmsForm((p) => ({ ...p, notify_on_critical: e.target.checked }))}
                className="accent-volt-500"
              />
              Immediate SMS on Critical alerts
            </label>
            <label className="flex items-center gap-1.5">
              <input
                type="checkbox"
                checked={smsForm.notify_on_warning}
                onChange={(e) => setSmsForm((p) => ({ ...p, notify_on_warning: e.target.checked }))}
                className="accent-volt-500"
              />
              Send SMS on Warning alerts
            </label>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={triggerTestSms}
              disabled={sendingTest || !(smsForm.effective_recipients?.length || smsForm.mobile_number)}
              className="flex items-center gap-1.5 rounded-md border border-line px-3 py-1.5 text-xs font-medium text-ink-900 hover:bg-slate-50 disabled:opacity-50"
            >
              <Send size={13} /> {sendingTest ? 'Sending…' : 'Send Test SMS'}
            </button>
            <button
              type="submit"
              disabled={savingSms}
              className="rounded-md bg-navy-900 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-navy-800 disabled:opacity-60"
            >
              {savingSms ? 'Saving…' : 'Save SMS Settings'}
            </button>
          </div>
        </div>
      </form>

      {/* SMS Notification History */}
      <div className="rounded-lg border border-line bg-white p-4 shadow-card space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <ShieldAlert size={16} className="text-ink-600" />
            <h2 className="text-sm font-semibold text-ink-900">SMS Notification History</h2>
          </div>
          <div className="flex flex-wrap gap-2 text-[11px] font-medium">
            <span className="rounded-full bg-good-500/10 px-2.5 py-0.5 text-good-600">
              Dispatched: {smsCounts.dispatched ?? 0}
            </span>
            <span className="rounded-full bg-slate-200 px-2.5 py-0.5 text-ink-600">
              Cooldown Suppressed: {smsCounts.SUPPRESSED_COOLDOWN ?? 0}
            </span>
            <span className="rounded-full bg-crit-500/10 px-2.5 py-0.5 text-crit-600">
              Failed: {smsCounts.FAILED ?? 0}
            </span>
          </div>
        </div>

        {smsLogs.length === 0 ? (
          <p className="py-4 text-center text-xs text-ink-500">No SMS notifications recorded yet. Trigger an alert or send a test SMS above.</p>
        ) : (
          <ul className="divide-y divide-line">
            {smsLogs.map((s) => (
              <li key={s.id} className="py-2.5 text-sm">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className={`rounded-full border px-2 py-0.5 text-[11px] font-semibold ${LEVEL_STYLES[s.severity] || 'bg-slate-100 text-ink-700 border-slate-200'}`}>
                      {s.severity}
                    </span>
                    <span className={`rounded-full border px-2 py-0.5 text-[11px] font-medium ${SMS_STATUS_STYLES[s.status] || ''}`}>
                      {SMS_STATUS_LABELS[s.status] || s.status}
                    </span>
                    {s.energy_dna_id && (
                      <Link to={`/panels/${s.energy_dna_id}`} className="font-mono text-xs text-volt-600 hover:underline">
                        {s.energy_dna_id}
                      </Link>
                    )}
                    {s.recipient_number && (
                      <span className="font-mono text-xs text-ink-500">→ {s.recipient_number}</span>
                    )}
                  </div>
                  <span className="flex items-center gap-1 text-xs text-ink-500">
                    <Clock size={12} /> {new Date(s.created_at).toLocaleString()}
                  </span>
                </div>
                <p className="mt-1 text-xs text-ink-800 font-mono bg-slate-50 rounded px-2.5 py-1.5 border border-line/60">
                  {s.message_body}
                </p>
                {s.error_detail && (
                  <p className="mt-1 text-[11px] text-ink-500">{s.error_detail}</p>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>

      {/* Fleet Alerts List */}
      <div className="space-y-2">
        <h2 className="text-sm font-semibold text-ink-900">Active &amp; Historical System Alerts</h2>
        {loading ? (
          <SkeletonTable rows={6} />
        ) : error ? (
          <EmptyState icon={Bell} title="Could not load alerts" description={error} />
        ) : alerts.length === 0 ? (
          <EmptyState icon={Bell} title="No alerts" description={showAcknowledged ? 'Nothing recorded yet.' : 'No unacknowledged alerts — all clear.'} />
        ) : (
          <ul className="space-y-2">
            {alerts.map((a) => (
              <li key={a.id} className={`flex flex-wrap items-center justify-between gap-3 rounded-lg border px-4 py-3 shadow-card ${LEVEL_STYLES[a.level]} bg-white`}>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2">
                    <span className={`rounded-full border px-2 py-0.5 text-[11px] font-semibold ${LEVEL_STYLES[a.level]}`}>{a.level}</span>
                    <Link to={`/panels/${a.energy_dna_id}`} className="break-all font-mono text-xs text-volt-600 hover:underline">{a.energy_dna_id}</Link>
                  </div>
                  <p className="mt-1 text-sm text-ink-900">{a.message}</p>
                  <p className="mt-0.5 text-xs text-ink-500">{new Date(a.created_at).toLocaleString()}</p>
                </div>
                {!a.is_acknowledged && (
                  <button onClick={() => acknowledge(a.id)} className="flex shrink-0 items-center gap-1.5 rounded-md border border-line px-3 py-1.5 text-xs font-medium text-ink-900 hover:bg-slate-50">
                    <Check size={13} /> Acknowledge
                  </button>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  )
}
