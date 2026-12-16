import { useMemo, useState } from 'react'

export type ToastType = 'success' | 'error' | 'info' | 'warning'

export interface ToastMessage {
  id: number
  type: ToastType
  text: string
}

let nextToastId = 1

/**
 * Хук уведомлений. Возвращает [messages, api].
 *
 * `api` создаётся один раз: методы зависят только от `setMessages` (стабильный
 * сеттер React) и модульного счётчика id, поэтому эффекты страниц не
 * перезапускаются из-за уведомлений (иначе получался цикл запросов).
 */
export function useToast() {
  const [messages, setMessages] = useState<ToastMessage[]>([])

  const api = useMemo(
    () => ({
      dismiss: (id: number) => setMessages((prev) => prev.filter((m) => m.id !== id)),
      success: (text: string) =>
        setMessages((prev) => [...prev.slice(-3), { id: nextToastId++, type: 'success', text }]),
      error: (text: string) =>
        setMessages((prev) => [...prev.slice(-3), { id: nextToastId++, type: 'error', text }]),
      info: (text: string) =>
        setMessages((prev) => [...prev.slice(-3), { id: nextToastId++, type: 'info', text }]),
      warning: (text: string) =>
        setMessages((prev) => [...prev.slice(-3), { id: nextToastId++, type: 'warning', text }]),
    }),
    []
  )

  return [messages, api] as const
}
