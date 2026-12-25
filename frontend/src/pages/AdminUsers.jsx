import { useEffect, useState } from 'react'
import { Users, Plus, ShieldCheck, ShieldOff, Phone } from 'lucide-react'
import api from '../services/api'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../components/Toast'
import EmptyState from '../components/EmptyState'
import { SkeletonTable } from '../components/LoadingSkeleton'

export default function AdminUsers() {
  const { isAdmin } = useAuth()
  const { push } = useToast()
  const [users, setUsers] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [showForm, setShowForm] = useState(false)
  const [editingPhoneId, setEditingPhoneId] = useState(null)
  const [phoneDraft, setPhoneDraft] = useState('')

  async function load() {
    setLoading(true)
    setError(null)
    try {
      const { data } = await api.get('/users')
      setUsers(data)
    } catch (err) {
      setError(err.response?.status === 403 ? 'Admin access required.' : 'Could not load users.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() }, [])

  async function deactivate(id) {
    try {
      await api.patch(`/users/${id}/deactivate`)
      push('User deactivated', 'success')
      load()
    } catch {
      push('Could not deactivate the user.', 'error')
    }
  }

  async function savePhone(id) {
    try {
      await api.patch(`/users/${id}/phone`, { phone_number: phoneDraft || null })
      push('Account mobile number updated for SMS alerts', 'success')
      setEditingPhoneId(null)
      load()
    } catch (err) {
      push(err.response?.data?.detail || 'Invalid mobile number format.', 'error')
    }
  }

  if (!isAdmin) {
    return <EmptyState icon={ShieldOff} title="Admin access required" description="This page is only available to ADMIN accounts." />
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0">
          <h1 className="text-lg font-semibold text-ink-900">Users</h1>
          <p className="text-sm text-ink-500">Manage ADMIN and OPERATOR accounts and registered SMS mobile numbers (§27).</p>
        </div>
        <button onClick={() => setShowForm((v) => !v)} className="flex items-center gap-1.5 rounded-md bg-navy-900 px-3.5 py-2 text-sm font-medium text-white hover:bg-navy-800">
          <Plus size={14} /> Add User
        </button>
      </div>

      {showForm && <CreateUserForm onDone={() => { setShowForm(false); load() }} pushToast={push} />}

      {loading ? (
        <SkeletonTable rows={5} />
      ) : error ? (
        <EmptyState icon={Users} title="Could not load users" description={error} />
      ) : (
        <div className="overflow-x-auto rounded-lg border border-line bg-white shadow-card">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-line text-left text-xs uppercase tracking-wide text-ink-500">
                <th className="px-4 py-3 font-medium">Name</th>
                <th className="px-4 py-3 font-medium">Email</th>
                <th className="px-4 py-3 font-medium">Mobile Number (SMS)</th>
                <th className="px-4 py-3 font-medium">Role</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 font-medium">Joined</th>
                <th className="px-4 py-3" />
              </tr>
            </thead>
            <tbody>
              {users.map((u) => (
                <tr key={u.id} className="border-b border-line last:border-0">
                  <td className="px-4 py-3 font-medium text-ink-900">{u.full_name}</td>
                  <td className="px-4 py-3 text-ink-500">{u.email}</td>
                  <td className="px-4 py-3">
                    {editingPhoneId === u.id ? (
                      <div className="flex items-center gap-1.5">
                        <input
                          type="text"
                          value={phoneDraft}
                          onChange={(e) => setPhoneDraft(e.target.value)}
                          placeholder="+919876543210"
                          className="w-36 rounded border border-line px-2 py-1 text-xs font-mono outline-none focus:border-volt-500"
                        />
                        <button onClick={() => savePhone(u.id)} className="rounded bg-navy-900 px-2 py-1 text-xs text-white">Save</button>
                        <button onClick={() => setEditingPhoneId(null)} className="text-xs text-ink-500 hover:underline">Cancel</button>
                      </div>
                    ) : (
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-xs text-ink-700">{u.phone_number || '—'}</span>
                        <button
                          onClick={() => { setEditingPhoneId(u.id); setPhoneDraft(u.phone_number || '') }}
                          className="inline-flex items-center gap-1 text-xs font-medium text-volt-600 hover:underline"
                        >
                          <Phone size={11} /> {u.phone_number ? 'Edit' : 'Add'}
                        </button>
                      </div>
                    )}
                  </td>
                  <td className="px-4 py-3">
                    <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2 py-0.5 text-xs font-medium text-ink-700">
                      {u.role === 'ADMIN' ? <ShieldCheck size={11} /> : null}{u.role}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${u.is_active ? 'bg-good-500/10 text-good-600' : 'bg-slate-200 text-ink-500'}`}>
                      {u.is_active ? 'Active' : 'Deactivated'}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-ink-500">{new Date(u.created_at).toLocaleDateString()}</td>
                  <td className="px-4 py-3 text-right">
                    {u.is_active && (
                      <button onClick={() => deactivate(u.id)} className="text-xs font-medium text-crit-600 hover:underline">Deactivate</button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

function CreateUserForm({ onDone, pushToast }) {
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [phoneNumber, setPhoneNumber] = useState('')
  const [password, setPassword] = useState('')
  const [role, setRole] = useState('OPERATOR')
  const [saving, setSaving] = useState(false)

  async function submit(e) {
    e.preventDefault()
    setSaving(true)
    try {
      await api.post('/users', {
        full_name: fullName,
        email,
        phone_number: phoneNumber || null,
        password,
        role,
      })
      pushToast('User created', 'success')
      onDone()
    } catch (err) {
      pushToast(err.response?.data?.detail || 'Could not create the user.', 'error')
    } finally {
      setSaving(false)
    }
  }

  return (
    <form onSubmit={submit} className="grid grid-cols-1 gap-3 rounded-lg border border-line bg-white p-4 shadow-card sm:grid-cols-2">
      <input required value={fullName} onChange={(e) => setFullName(e.target.value)} placeholder="Full name" className="rounded-md border border-line px-3 py-2 text-sm outline-none focus:border-volt-500" />
      <input required type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="Email" className="rounded-md border border-line px-3 py-2 text-sm outline-none focus:border-volt-500" />
      <input type="text" value={phoneNumber} onChange={(e) => setPhoneNumber(e.target.value)} placeholder="Mobile number for SMS alerts (e.g. +919876543210)" className="rounded-md border border-line px-3 py-2 text-sm font-mono outline-none focus:border-volt-500" />
      <input required type="password" minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Temporary password (min 8 chars)" className="rounded-md border border-line px-3 py-2 text-sm outline-none focus:border-volt-500" />
      <select value={role} onChange={(e) => setRole(e.target.value)} className="sm:col-span-2 rounded-md border border-line px-3 py-2 text-sm outline-none focus:border-volt-500">
        <option value="OPERATOR">Operator</option>
        <option value="ADMIN">Admin</option>
      </select>
      <button type="submit" disabled={saving} className="sm:col-span-2 rounded-md bg-navy-900 py-2 text-sm font-medium text-white hover:bg-navy-800 disabled:opacity-60">
        {saving ? 'Creating…' : 'Create User'}
      </button>
    </form>
  )
}
