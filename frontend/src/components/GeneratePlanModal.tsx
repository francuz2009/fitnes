import { useState } from 'react'
import type { PlanPeriod } from '../api'

interface Props {
  open: boolean
  clientName: string
  defaultWeeklySessions?: number
  onCancel: () => void
  onSubmit: (payload: {
    period: PlanPeriod
    focus?: string
    exercise_count?: number
    duration_minutes?: number
    weekly_sessions?: number
  }) => void
  isLoading?: boolean
}

const FOCUS_OPTIONS = [
  { value: 'full_body', label: 'Всё тело' },
  { value: 'legs', label: 'Ноги' },
  { value: 'chest', label: 'Грудь' },
  { value: 'back', label: 'Спина' },
  { value: 'shoulders', label: 'Плечи' },
  { value: 'arms', label: 'Руки' },
  { value: 'core', label: 'Пресс' },
]

export function GeneratePlanModal({
  open,
  clientName,
  defaultWeeklySessions,
  onCancel,
  onSubmit,
  isLoading = false,
}: Props) {
  const [period, setPeriod] = useState<PlanPeriod>('week')
  const [focus, setFocus] = useState('full_body')
  const [exerciseCount, setExerciseCount] = useState(5)
  const [duration, setDuration] = useState<number | undefined>(undefined)
  const [weeklySessions, setWeeklySessions] = useState<number | undefined>(
    defaultWeeklySessions
  )

  if (!open) return null

  const handleSubmit = () => {
    if (period === 'single') {
      onSubmit({
        period,
        focus,
        exercise_count: exerciseCount,
        duration_minutes: duration,
      })
    } else {
      onSubmit({ period, weekly_sessions: weeklySessions })
    }
  }

  return (
    <div className="fixed inset-0 z-40 bg-black/50 flex items-center justify-center p-4">
      <div className="bg-white rounded-xl shadow-xl max-w-lg w-full p-6">
        <h2 className="text-xl font-bold mb-1">🪄 Сгенерировать план</h2>
        <p className="text-sm text-gray-500 mb-4">Клиент: {clientName}</p>

        <div className="mb-4">
          <label className="block text-sm font-medium text-gray-700 mb-2">
            Период
          </label>
          <div className="grid grid-cols-3 gap-2">
            {(['single', 'week', 'month'] as PlanPeriod[]).map((p) => (
              <button
                key={p}
                onClick={() => setPeriod(p)}
                className={`px-3 py-2 rounded-lg border text-sm font-medium ${
                  period === p
                    ? 'bg-blue-600 text-white border-blue-600'
                    : 'bg-white text-gray-700 border-gray-300 hover:border-blue-400'
                }`}
              >
                {p === 'single'
                  ? '1 тренировка'
                  : p === 'week'
                    ? 'Неделя'
                    : 'Месяц (4 нед.)'}
              </button>
            ))}
          </div>
        </div>

        {period === 'single' && (
          <>
            <div className="mb-4">
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Фокус
              </label>
              <select
                value={focus}
                onChange={(e) => setFocus(e.target.value)}
                className="w-full px-3 py-2 border rounded-lg"
              >
                {FOCUS_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </select>
            </div>
            <div className="mb-4">
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Количество упражнений: {exerciseCount}
              </label>
              <input
                type="range"
                min={3}
                max={10}
                value={exerciseCount}
                onChange={(e) => setExerciseCount(+e.target.value)}
                className="w-full"
              />
            </div>
            <div className="mb-4">
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Длительность (мин, опционально)
              </label>
              <input
                type="number"
                min={10}
                max={180}
                value={duration ?? ''}
                onChange={(e) =>
                  setDuration(e.target.value ? +e.target.value : undefined)
                }
                className="w-full px-3 py-2 border rounded-lg"
                placeholder="Например, 45"
              />
            </div>
          </>
        )}

        {period !== 'single' && (
          <div className="mb-4">
            <label className="block text-sm font-medium text-gray-700 mb-2">
              Тренировок в неделю (по умолчанию из профиля)
            </label>
            <input
              type="number"
              min={1}
              max={7}
              value={weeklySessions ?? ''}
              onChange={(e) =>
                setWeeklySessions(e.target.value ? +e.target.value : undefined)
              }
              className="w-full px-3 py-2 border rounded-lg"
              placeholder="Например, 3"
            />
          </div>
        )}

        {period === 'month' && (
          <p className="mb-4 text-sm text-yellow-800 bg-yellow-50 border border-yellow-200 rounded p-3">
            ⏳ Месячный план = 4 генерации. Займёт 3–5 минут.
          </p>
        )}

        <div className="flex justify-end gap-3">
          <button
            onClick={onCancel}
            disabled={isLoading}
            className="px-4 py-2 rounded-lg border border-gray-300 hover:bg-gray-50"
          >
            Отмена
          </button>
          <button
            onClick={handleSubmit}
            disabled={isLoading}
            className="px-4 py-2 rounded-lg bg-blue-600 text-white font-semibold hover:bg-blue-700 disabled:opacity-50"
          >
            {isLoading ? 'Запуск...' : 'Сгенерировать'}
          </button>
        </div>
      </div>
    </div>
  )
}
