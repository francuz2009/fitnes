import { useEffect, useState } from 'react'

export type ToastType = 'success' | 'error' | 'info' | 'warning'

export interface ToastMessage {
  id: number
  type: ToastType
  text: string
}

interface ToastProps {
  messages: ToastMessage[]
  onDismiss: (id: number) => void
}

const styles: Record<ToastType, string> = {
  success: 'bg-green-50 border-green-200 text-green-900',
  error: 'bg-red-50 border-red-200 text-red-900',
  info: 'bg-blue-50 border-blue-200 text-blue-900',
  warning: 'bg-yellow-50 border-yellow-200 text-yellow-900',
}

const icons: Record<ToastType, string> = {
  success: '✅',
  error: '❌',
  info: 'ℹ️',
  warning: '⚠️',
}

export function ToastStack({ messages, onDismiss }: ToastProps) {
  return (
    <div className="fixed top-4 right-4 z-50 flex flex-col gap-2 max-w-sm">
      {messages.map((m) => (
        <ToastItem key={m.id} message={m} onDismiss={onDismiss} />
      ))}
    </div>
  )
}

function ToastItem({
  message,
  onDismiss,
}: {
  message: ToastMessage
  onDismiss: (id: number) => void
}) {
  useEffect(() => {
    const timer = setTimeout(() => onDismiss(message.id), 5000)
    return () => clearTimeout(timer)
  }, [message.id, onDismiss])

  return (
    <div
      className={`flex items-start gap-3 p-4 border rounded-lg shadow-lg animate-slide-in ${styles[message.type]}`}
    >
      <span className="text-lg">{icons[message.type]}</span>
      <p className="flex-1 text-sm">{message.text}</p>
      <button
        onClick={() => onDismiss(message.id)}
        className="text-gray-400 hover:text-gray-600 text-sm"
      >
        ✕
      </button>
    </div>
  )
}

export function useToast() {
  const [messages, setMessages] = useState<ToastMessage[]>([])
  const [nextId, setNextId] = useState(1)

  const push = (type: ToastType, text: string) => {
    setMessages((prev) => [...prev, { id: nextId, type, text }])
    setNextId((n) => n + 1)
  }

  const dismiss = (id: number) => {
    setMessages((prev) => prev.filter((m) => m.id !== id))
  }

  return {
    messages,
    dismiss,
    success: (text: string) => push('success', text),
    error: (text: string) => push('error', text),
    info: (text: string) => push('info', text),
    warning: (text: string) => push('warning', text),
  }
}
