import { createContext, useCallback, useContext, useState } from 'react'
import { CheckCircle2, XCircle, Info, X } from 'lucide-react'

const ToastContext = createContext(null)
let idCounter = 0

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([])

  const remove = useCallback((id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id))
  }, [])

  const push = useCallback((message, type = 'info') => {
    const id = ++idCounter
    setToasts((prev) => [...prev, { id, message, type }])
    setTimeout(() => remove(id), 4500)
  }, [remove])

  return (
    <ToastContext.Provider value={{ push }}>
      {children}
      <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2">
        {toasts.map((t) => (
          <ToastItem key={t.id} toast={t} onClose={() => remove(t.id)} />
        ))}
      </div>
    </ToastContext.Provider>
  )
}

function ToastItem({ toast, onClose }) {
  const styles = {
    success: { icon: CheckCircle2, border: 'border-good-500', text: 'text-good-600' },
    error: { icon: XCircle, border: 'border-crit-500', text: 'text-crit-600' },
    info: { icon: Info, border: 'border-volt-500', text: 'text-volt-600' },
  }[toast.type] || { icon: Info, border: 'border-volt-500', text: 'text-volt-600' }
  const Icon = styles.icon

  return (
    <div className={`flex min-w-[280px] max-w-sm items-start gap-2 rounded-lg border-l-4 ${styles.border} bg-white px-4 py-3 shadow-lg`}>
      <Icon size={18} className={`mt-0.5 flex-shrink-0 ${styles.text}`} />
      <p className="flex-1 text-sm text-ink-900">{toast.message}</p>
      <button onClick={onClose} className="text-ink-300 hover:text-ink-500">
        <X size={16} />
      </button>
    </div>
  )
}

export function useToast() {
  const ctx = useContext(ToastContext)
  if (!ctx) throw new Error('useToast must be used within a ToastProvider')
  return ctx
}
