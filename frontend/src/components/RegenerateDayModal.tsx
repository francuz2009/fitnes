import { useState } from 'react'
import { Modal, Button, Textarea, Alert, Text } from './ui'
import { IconSparkles } from './icons'

interface Props {
  open: boolean
  day: { day_of_week: number; focus: string; exercises: unknown[] } | null
  isLoading: boolean
  onCancel: () => void
  onSubmit: (feedback: string) => void
}

/** Перегенерация одного дня с подсказкой тренеру. */
export function RegenerateDayModal({ open, day, isLoading, onCancel, onSubmit }: Props) {
  const [feedback, setFeedback] = useState('')
  // Сброс текста при открытии другого дня — во время рендера, без эффекта.
  const currentKey = open && day ? String(day.day_of_week) : null
  const [loadedKey, setLoadedKey] = useState<string | null>(null)
  if (currentKey !== loadedKey) {
    setLoadedKey(currentKey)
    setFeedback('')
  }

  if (!day) return null

  return (
    <Modal
      open={open}
      title="Перегенерировать день через ИИ"
      description={`День ${day.day_of_week} · ${day.focus}`}
      onClose={onCancel}
      footer={
        <>
          <Button variant="outline" onClick={onCancel} disabled={isLoading}>
            Отмена
          </Button>
          <Button
            leadingIcon={<IconSparkles size={14} />}
            onClick={() => onSubmit(feedback)}
            loading={isLoading}
          >
            Перегенерировать
          </Button>
        </>
      }
    >
      <div className="space-y-3">
        <Textarea
          label="Что изменить? (опционально)"
          rows={3}
          value={feedback}
          onChange={(event) => setFeedback(event.target.value)}
          placeholder="Например: слишком много жимов — замени на тяги; добавь упражнение на пресс"
          disabled={isLoading}
        />
        <Alert tone="info">
          <Text variant="body-sm">
            ИИ перегенерирует только этот день — остальные не изменятся. Обычно 15–30 сек.
          </Text>
        </Alert>
      </div>
    </Modal>
  )
}
