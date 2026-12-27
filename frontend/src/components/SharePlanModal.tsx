import { useMemo, useState } from 'react'
import type { PlanFull } from '../api'
import { Alert, Button, Modal, Text } from './ui'
import { copyText } from '../lib/clipboard'
import {
  MAX_MESSENGER_TEXT,
  SHARE_CHANNELS,
  buildPlanShareText,
  buildShareLink,
  fitShareText,
  type ShareChannel,
} from '../lib/sharePlan'

export interface SharePlanModalProps {
  open: boolean
  plan: PlanFull | null
  onClose: () => void
  /** Уведомление в UI (тост); необязательно. */
  onNotify?: (message: string, tone: 'success' | 'error') => void
}

function openChannel(link: string) {
  if (typeof window === 'undefined') return
  window.open(link, '_blank', 'noopener,noreferrer')
}

/** Тело диалога монтируется заново при каждом открытии — состояние сбрасывается без эффектов. */
function SharePlanBody({
  plan,
  onClose,
  onNotify,
}: Omit<SharePlanModalProps, 'open' | 'plan'> & { plan: PlanFull }) {
  const fullText = useMemo(() => buildPlanShareText(plan), [plan])
  const fitted = useMemo(() => fitShareText(fullText), [fullText])
  const [showFallback, setShowFallback] = useState(false)

  const share = (channel: ShareChannel) => {
    const option = SHARE_CHANNELS.find((item) => item.id === channel)
    const link = buildShareLink(channel, fitted.text)
    if (!link) {
      setShowFallback(true)
      onNotify?.(
        `Не удалось открыть ${option?.label ?? 'мессенджер'} — скопируйте текст вручную`,
        'error'
      )
      return
    }
    openChannel(link)
  }

  const copy = async () => {
    const copied = await copyText(fitted.text)
    setShowFallback(!copied)
    onNotify?.(
      copied
        ? 'Список упражнений скопирован'
        : 'Не удалось скопировать автоматически — выделите текст и нажмите Ctrl+C',
      copied ? 'success' : 'error'
    )
  }

  return (
    <Modal
      open
      title="Поделиться списком"
      description={
        plan.status === 'approved'
          ? 'План утверждён — отправьте список упражнений в мессенджер.'
          : 'План не утверждён: уйдёт черновик, после утверждения текст может измениться.'
      }
      onClose={onClose}
      className="max-w-2xl"
      footer={
        <>
          <Button variant="outline" onClick={onClose}>
            Закрыть
          </Button>
          <Button variant="secondary" onClick={copy}>
            Скопировать текст
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        {plan.status !== 'approved' ? (
          <Alert tone="warning">
            Отправляется текущая версия плана — клиент увидит её до утверждения.
          </Alert>
        ) : null}

        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          {SHARE_CHANNELS.map((channel) => (
            <Button
              key={channel.id}
              variant="outline"
              block
              onClick={() => share(channel.id)}
              title={channel.hint}
            >
              {channel.label}
            </Button>
          ))}
        </div>

        {fitted.truncated ? (
          <Alert tone="info">
            Текст длиннее лимита мессенджера ({MAX_MESSENGER_TEXT} символов) — в чат уйдёт не весь
            план. Полный список можно скопировать и отправить вручную.
          </Alert>
        ) : null}

        <div>
          <Text variant="caption" className="mb-1.5 uppercase tracking-wide">
            Предпросмотр · {fitted.text.length} символов
          </Text>
          <textarea
            readOnly
            value={fitted.text}
            aria-label="Текст списка упражнений"
            className="max-h-64 min-h-40 w-full resize-none rounded-xl border border-border bg-muted/40 px-4 py-3 font-mono text-xs leading-relaxed text-foreground focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-primary/25"
          />
        </div>

        {showFallback ? (
          <Alert tone="error">
            Буфер обмена недоступен автоматически. Выделите текст выше и скопируйте вручную
            (Ctrl+C / ⌘+C).
          </Alert>
        ) : null}
      </div>
    </Modal>
  )
}

export function SharePlanModal({ open, plan, onClose, onNotify }: SharePlanModalProps) {
  if (!open || !plan) return null
  return <SharePlanBody plan={plan} onClose={onClose} onNotify={onNotify} />
}
