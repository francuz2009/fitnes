import { useEffect, useState } from 'react'
import { Modal } from './AppShell'
import { IconSparkles } from './icons'

interface Props {
  open: boolean
  day: { day_of_week: number; focus: string; exercises: unknown[] } | null
  isLoading: boolean
  onCancel: () => void
  onSubmit: (feedback: string) => void
}

export function RegenerateDayModal({
  open,
  day,
  isLoading,
  onCancel,
  onSubmit,
}: Props) {
  const [feedback, setFeedback] = useState('')

  useEffect(() => {
    if (open) setFeedback('')
  }, [open, day?.day_of_week])

  if (!day) return null

  return (
    <Modal
      open={open}
      title="Перегенерировать день через ИИ"
      description={`День ${day.day_of_week} · ${day.focus}`}
      onClose={onCancel}
      footer={
        <>
          <button
            type="button"
            className="btn-secondary"
            onClick={onCancel}
            disabled={isLoading}
          >
            Отмена
          </button>
          <button
            type="button"
            className="btn-primary"
            onClick={() => onSubmit(feedback)}
            disabled={isLoading}
          >
            <IconSparkles size={14} />
            {isLoading ? 'Генерируем…' : 'Перегенерировать'}
          </button>
        </>
      }
    >
      <div className="space-y-3">
        <label className="label" htmlFor="regenerate-feedback">
          Что изменить? (опционально)
        </label>
        <textarea
          id="regenerate-feedback"
          className="input resize-none"
          rows={3}
          value={feedback}
          onChange={(event) => setFeedback(event.target.value)}
          placeholder="Например: слишком много жимов — замени на тяги; добавь упражнение на пресс"
          disabled={isLoading}
        />
        <p className="text-xs text-slate-500">
          ИИ перегенерирует только этот день — остальные не изменятся. Обычно
          занимает 15–30 сек.
        </p>
      </div>
    </Modal>
  )
}
