import { useEffect, useMemo, useState } from 'react'
import type { TrainingDay } from '../api'
import { logClientWorkout } from '../api'
import { Modal } from './AppShell'
import { ToastStack } from './Toast'
import { useToast } from './useToast'
import { IconCheck, IconClock } from './icons'
import { WEEKDAYS_FULL, parseRir } from '../lib/plan'

interface Props {
  open: boolean
  planId: number | null
  day: (TrainingDay & { index: number }) | null
  onClose: () => void
  onSaved: () => void
}

interface EntryState {
  sets_done: number
  reps_done: string
  weight_kg: string
  notes: string
}

const initialEntry = (
  sets: number | null,
  reps: string | null,
  weight: number | null
): EntryState => ({
  sets_done: sets ?? 0,
  reps_done: reps ?? '',
  weight_kg: weight !== null && weight !== undefined ? String(weight) : '',
  notes: '',
})

export function WorkoutLogModal({
  open,
  planId,
  day,
  onClose,
  onSaved,
}: Props) {
  const [toasts, toast] = useToast()
  const [entries, setEntries] = useState<Record<number, EntryState>>({})
  const [isSaving, setIsSaving] = useState(false)
  const [timer, setTimer] = useState<{
    active: boolean
    remaining: number
    label: string
  }>({
    active: false,
    remaining: 0,
    label: '',
  })

  // Инициализация entries при открытии другого дня
  useEffect(() => {
    if (!open || !day) return
    const init: Record<number, EntryState> = {}
    for (const ex of day.exercises) {
      init[ex.exercise_variant_id] = initialEntry(
        ex.sets,
        ex.reps,
        ex.weight_kg ?? null
      )
    }
    setEntries(init)
    setTimer({ active: false, remaining: 0, label: '' })
  }, [open, day])

  // Таймер отдыха
  useEffect(() => {
    if (!timer.active) return
    if (timer.remaining <= 0) {
      toast.success('Отдых завершён — можно продолжать')
      setTimer({ active: false, remaining: 0, label: '' })
      return
    }
    const t = window.setTimeout(
      () => setTimer((prev) => ({ ...prev, remaining: prev.remaining - 1 })),
      1000
    )
    return () => window.clearTimeout(t)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [timer])

  const updateEntry = (variantId: number, patch: Partial<EntryState>) => {
    setEntries((prev) => ({
      ...prev,
      [variantId]: { ...prev[variantId], ...patch },
    }))
  }

  const startRest = (seconds: number, label: string) => {
    setTimer({ active: true, remaining: seconds, label })
  }

  const skipRest = () => setTimer({ active: false, remaining: 0, label: '' })

  const save = async () => {
    if (!planId || !day) return
    setIsSaving(true)
    try {
      const payload = {
        plan_id: planId,
        day_index: day.index,
        entries: day.exercises.map((ex) => {
          const e =
            entries[ex.exercise_variant_id] ??
            initialEntry(ex.sets, ex.reps, ex.weight_kg ?? null)
          return {
            exercise_variant_id: ex.exercise_variant_id,
            sets_done: e.sets_done > 0 ? e.sets_done : null,
            reps_done: e.reps_done.trim() || null,
            weight_kg: e.weight_kg ? Number(e.weight_kg) : null,
            notes: e.notes.trim() || null,
          }
        }),
      }
      const res = await logClientWorkout(payload)
      toast.success(`Тренировка записана: ${res.saved} упражнений`)
      onSaved()
      onClose()
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } } }
      toast.error(e.response?.data?.detail ?? 'Не удалось сохранить тренировку')
    } finally {
      setIsSaving(false)
    }
  }

  const totalPlanned = useMemo(
    () => (day?.exercises ?? []).reduce((s, ex) => s + (ex.sets ?? 0), 0),
    [day]
  )
  const totalDone = useMemo(
    () => Object.values(entries).reduce((s, e) => s + e.sets_done, 0),
    [entries]
  )

  return (
    <>
      <ToastStack messages={toasts} onDismiss={toast.dismiss} />

      <Modal
        open={open && day !== null}
        title={
          day
            ? `Тренировка · ${WEEKDAYS_FULL[day.day_of_week - 1]}`
            : 'Тренировка'
        }
        description={
          day ? `${day.focus} · ${day.exercises.length} упражнений` : undefined
        }
        onClose={onClose}
        footer={
          <>
            <button type="button" className="btn-secondary" onClick={onClose}>
              Отмена
            </button>
            <button
              type="button"
              className="btn-primary"
              onClick={save}
              disabled={isSaving}
            >
              <IconCheck size={15} />
              {isSaving
                ? 'Сохраняем…'
                : `Завершить (${totalDone}/${totalPlanned} сетов)`}
            </button>
          </>
        }
      >
        {!day ? null : (
          <div className="space-y-4">
            {timer.active ? (
              <div className="flex items-center gap-3 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3">
                <IconClock size={18} className="text-emerald-600" />
                <div className="flex-1">
                  <p className="text-sm font-semibold text-emerald-900">
                    Отдых {timer.remaining} с · {timer.label}
                  </p>
                  <p className="text-xs text-emerald-700">
                    Следующий подход — после сигнала
                  </p>
                </div>
                <button
                  type="button"
                  onClick={skipRest}
                  className="btn-secondary btn-sm"
                >
                  Пропустить
                </button>
              </div>
            ) : null}

            <div className="max-h-[60vh] space-y-3 overflow-y-auto pr-1">
              {day.exercises.map((ex, exIdx) => {
                const e =
                  entries[ex.exercise_variant_id] ??
                  initialEntry(ex.sets, ex.reps, ex.weight_kg ?? null)
                const rir = parseRir(ex.intensity_note)
                const rest = ex.rest_sec ?? 90
                return (
                  <div
                    key={`${ex.exercise_variant_id}-${exIdx}`}
                    className="rounded-xl border border-slate-200 p-4"
                  >
                    <div className="mb-2 flex items-start justify-between gap-3">
                      <div>
                        <p className="font-semibold text-slate-900">
                          {ex.exercise_name}
                        </p>
                        <div className="mt-1 flex flex-wrap gap-1.5">
                          <span className="chip">
                            план: {ex.sets} × {ex.reps}
                          </span>
                          {rir !== null ? (
                            <span className="chip">RIR {rir}</span>
                          ) : null}
                          <span className="chip">отдых {rest} с</span>
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={() => startRest(rest, ex.exercise_name)}
                        className="btn-ghost btn-sm whitespace-nowrap"
                        title="Запустить таймер отдыха"
                      >
                        <IconClock size={14} />
                        Отдых
                      </button>
                    </div>

                    <div className="mt-3 grid grid-cols-3 gap-2">
                      <div>
                        <label className="label text-xs">Подходов</label>
                        <input
                          type="number"
                          min={0}
                          max={20}
                          value={e.sets_done}
                          onChange={(ev) =>
                            updateEntry(ex.exercise_variant_id, {
                              sets_done: Number(ev.target.value),
                            })
                          }
                          className="input"
                        />
                      </div>
                      <div>
                        <label className="label text-xs">Повторы</label>
                        <input
                          className="input"
                          value={e.reps_done}
                          onChange={(ev) =>
                            updateEntry(ex.exercise_variant_id, {
                              reps_done: ev.target.value,
                            })
                          }
                          placeholder="10-10-8"
                        />
                      </div>
                      <div>
                        <label className="label text-xs">Вес, кг</label>
                        <input
                          type="number"
                          step={0.5}
                          min={0}
                          className="input"
                          value={e.weight_kg}
                          onChange={(ev) =>
                            updateEntry(ex.exercise_variant_id, {
                              weight_kg: ev.target.value,
                            })
                          }
                          placeholder="—"
                        />
                      </div>
                    </div>

                    <div className="mt-2">
                      <label className="label text-xs">
                        Заметка (опционально)
                      </label>
                      <input
                        className="input"
                        value={e.notes}
                        onChange={(ev) =>
                          updateEntry(ex.exercise_variant_id, {
                            notes: ev.target.value,
                          })
                        }
                        placeholder="Тяжело дался последний подход"
                      />
                    </div>
                  </div>
                )
              })}
            </div>
          </div>
        )}
      </Modal>
    </>
  )
}
