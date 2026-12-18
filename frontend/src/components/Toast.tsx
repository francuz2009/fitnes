import { useEffect } from 'react'
import type { ReactNode } from 'react'
import { Alert } from './ui/alert/Alert'
import type { AlertTone } from './ui/alert/Alert'
import { IconAlert, IconCheck, IconInfo, IconX } from './icons'

export type ToastType = 'success' | 'error' | 'info' | 'warning'

export interface ToastMessage {
  id: number
  type: ToastType
  text: string
}

const toneByType: Record<ToastType, AlertTone> = {
  success: 'success',
  error: 'danger',
  info: 'info',
  warning: 'warning',
}

const icons: Record<ToastType, typeof IconInfo> = {
  success: IconCheck,
  error: IconAlert,
  info: IconInfo,
  warning: IconAlert,
}

interface ToastStackProps {
  messages: ToastMessage[]
  onDismiss: (id: number) => void
}

/** Стек уведомлений поверх интерфейса (aria-live, авто-скрытие, ручное закрытие). */
export function ToastStack({ messages, onDismiss }: ToastStackProps) {
  return (
    <div
      className="pointer-events-none fixed inset-x-0 top-4 z-[60] flex flex-col items-center gap-2 px-4 sm:items-end sm:pr-6"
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
  const Icon = icons[message.type]

  useEffect(() => {
    const timer = window.setTimeout(() => onDismiss(message.id), 4800)
    return () => window.clearTimeout(timer)
  }, [message.id, onDismiss])

  return (
    <Alert
      tone={toneByType[message.type]}
      className="toast-enter pointer-events-auto w-full max-w-sm bg-surface shadow-lg"
    >
      <div className="flex items-start gap-2">
        <Icon size={16} className="mt-0.5 hidden" aria-hidden="true" />
        <span className="flex-1 text-sm font-medium text-foreground">{message.text}</span>
        <button
          type="button"
          onClick={() => onDismiss(message.id)}
          className="rounded-md p-1 text-muted-foreground transition hover:bg-muted hover:text-foreground"
          aria-label="Закрыть уведомление"
        >
          <IconX size={14} />
        </button>
      </div>
    </Alert>
  )
}

export type { AlertTone }

export function InlineAlert({
  tone = 'info',
  title,
  children,
}: {
  tone?: AlertTone
  title?: string
  children?: ReactNode
}) {
  return (
    <Alert tone={tone} title={title}>
      {children}
    </Alert>
  )
}
