import { useEffect } from 'react'
import type { ReactNode } from 'react'
import { IconAlert, IconCheck, IconInfo, IconX } from './icons'

export type ToastType = 'success' | 'error' | 'info' | 'warning'

export interface ToastMessage {
  id: number
  type: ToastType
  text: string
}

const styles: Record<ToastType, { ring: string; icon: string; Icon: typeof IconInfo }> = {
  success: { ring: 'ring-emerald-200', icon: 'text-emerald-600', Icon: IconCheck },
  error: { ring: 'ring-rose-200', icon: 'text-rose-600', Icon: IconAlert },
  info: { ring: 'ring-sky-200', icon: 'text-sky-600', Icon: IconInfo },
  warning: { ring: 'ring-amber-200', icon: 'text-amber-600', Icon: IconAlert },
}

interface ToastStackProps {
  messages: ToastMessage[]
  onDismiss: (id: number) => void
}

export function ToastStack({ messages, onDismiss }: ToastStackProps) {
  return (
    <div
      className="pointer-events-none fixed inset-x-0 top-4 z-50 flex flex-col items-center gap-2 px-4 sm:items-end sm:pr-6"
      aria-live="polite"
      aria-atomic="false"
    >
      {messages.map((message) => (
        <ToastItem key={message.id} message={message} onDismiss={onDismiss} />
      ))}
    </div>
  )
}

function ToastItem({ message, onDismiss }: { message: ToastMessage; onDismiss: (id: number) => void }) {
  const style = styles[message.type]
  const Icon = style.Icon

  useEffect(() => {
    const timer = window.setTimeout(() => onDismiss(message.id), 4800)
    return () => window.clearTimeout(timer)
  }, [message.id, onDismiss])

  return (
    <div
      role="status"
      className={`toast-enter pointer-events-auto flex w-full max-w-sm items-start gap-3 rounded-xl bg-white p-3.5 shadow-lg ring-1 ${style.ring}`}
    >
      <Icon size={18} className={`mt-0.5 shrink-0 ${style.icon}`} />
      <p className="flex-1 text-sm font-medium text-slate-700">{message.text}</p>
      <button
        type="button"
        onClick={() => onDismiss(message.id)}
        className="rounded-md p-1 text-slate-400 transition hover:bg-slate-100 hover:text-slate-600"
        aria-label="Закрыть уведомление"
      >
        <IconX size={14} />
      </button>
    </div>
  )
}

export function InlineAlert({
  tone = 'info',
  title,
  children,
}: {
  tone?: 'info' | 'warning' | 'error' | 'success'
  title?: string
  children?: ReactNode
}) {
  const tones = {
    info: 'border-sky-200 bg-sky-50 text-sky-800',
    warning: 'border-amber-200 bg-amber-50 text-amber-900',
    error: 'border-rose-200 bg-rose-50 text-rose-800',
    success: 'border-emerald-200 bg-emerald-50 text-emerald-800',
  }
  return (
    <div className={`rounded-xl border px-4 py-3 text-sm ${tones[tone]}`}>
      {title ? <p className="mb-1 font-semibold">{title}</p> : null}
      {children ? <div className="space-y-1 leading-relaxed">{children}</div> : null}
    </div>
  )
}
