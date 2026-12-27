import { useEffect, useState } from 'react'
import type { TrainingDay } from '../api'
import { logClientWorkout } from '../api'
import { Alert, Badge, Button, Modal, Text } from './ui'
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

const initialEntry = (sets: number | null, reps: string | null, weight: number | null): EntryState => ({
  sets_done: sets ?? 0,
  reps_done: reps ?? '',
  weight_kg: weight !== null && weight !== undefined ? String(weight) : '',
  notes: '',
})

const EMPTY_TIMER = { active: false, remaining: 0, label: '' }

/** Журнал фактического выполнения: подходы, повторы, веса и таймер отдыха. */
export function WorkoutLogModal({ open, planId, day, onClose, onSaved }: Props) {
  const [toasts, toast] = useToast()
  const [entries, setEntries] = useState<Record<number, EntryState>>({})
  const [isSaving, setIsSaving] = useState(false)
  const [timer, setTimer] = useState(EMPTY_TIMER)

  // При открытии другого дня стартовые значения пересчитываются во время рендера
  // (паттерн «adjust state when props change»), без setState в эффекте.
  const currentKey = open && day ? String(day.index) : null
  const [loadedKey, setLoadedKey] = useState<string | null>(null)
  if (currentKey !== loadedKey) {
    setLoadedKey(currentKey)
    if (day) {
      const init: Record<number, EntryState> = {}
      for (const ex of day.exercises) {
        init[ex.exercise_variant_id] = initialEntry(ex.sets, ex.reps, ex.weight_kg ?? null)
      }
      setEntries(init)
    }
    setTimer(EMPTY_TIMER)
  }

  // Таймер отдыха: тик уменьшает остаток, ноль завершает таймер в том же колбэке.
  const active = timer.active
  const remaining = timer.remaining

  useEffect(() => {
    if (!active) return
    const t = window.setTimeout(() => {
      setTimer((prev) => {
        if (prev.remaining <= 1) {
          return EMPTY_TIMER
        }
        return { ...prev, remaining: prev.remaining - 1 }
      })
    }, 1000)
    return () => window.clearTimeout(t)
  }, [active, remaining])

  // Сообщение о завершении отдыха — из колбэка отложенной задачи, не в рендере.
  const label = timer.label
  useEffect(() => {
    if (active || !label) return
    const t = window.setTimeout(() => toast.success('Отдых завершён — можно продолжать'), 0)
    return () => window.clearTimeout(t)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [active])

  const updateEntry = (variantId: number, patch: Partial<EntryState>) => {
    setEntries((prev) => ({ ...prev, [variantId]: { ...prev[variantId], ...patch } }))
  }

  const save = async () => {
    if (!planId || !day) return
    setIsSaving(true)
    try {
      const payload = {
        plan_id: planId,
        day_index: day.index,
        entries: day.exercises.map((ex) => {
          const e = entries[ex.exercise_variant_id] ?? initialEntry(ex.sets, ex.reps, ex.weight_kg ?? null)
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

  const totalPlanned = (day?.exercises ?? []).reduce((s, ex) => s + (ex.sets ?? 0), 0)
  const totalDone = Object.values(entries).reduce((s, e) => s + e.sets_done, 0)

  const fieldClass =
    'h-10 w-full rounded-lg border border-border bg-surface px-2.5 text-sm outline-none focus:border-primary focus:ring-[3px] focus:ring-primary/25'

  return (
    <>
      <ToastStack messages={toasts} onDismiss={toast.dismiss} />

      <Modal
        open={open && day !== null}
        title={day ? `Тренировка · ${WEEKDAYS_FULL[day.day_of_week - 1]}` : 'Тренировка'}
        description={day ? `${day.focus} · ${day.exercises.length} упражнений` : undefined}
        onClose={onClose}
        footer={
          <>
            <Button variant="outline" onClick={onClose}>
              Отмена
            </Button>
            <Button leadingIcon={<IconCheck size={15} />} onClick={save} loading={isSaving}>
              {`Завершить (${totalDone}/${totalPlanned} сетов)`}
            </Button>
          </>
        }
      >
        {!day ? null : (
          <div className="space-y-4">
            {timer.active ? (
              <Alert tone="success">
                <div className="flex items-center gap-3">
                  <IconClock size={18} />
                  <div className="flex-1">
                    <Text variant="body" className="font-semibold">
                      Отдых {timer.remaining} с · {timer.label}
                    </Text>
                    <Text variant="caption">Следующий подход — после сигнала</Text>
                  </div>
                  <Button variant="outline" size="sm" onClick={() => setTimer(EMPTY_TIMER)}>
                    Пропустить
                  </Button>
                </div>
              </Alert>
            ) : null}

            <div className="max-h-[60vh] space-y-3 overflow-y-auto pr-1">
              {day.exercises.map((ex, exIdx) => {
                const e = entries[ex.exercise_variant_id] ?? initialEntry(ex.sets, ex.reps, ex.weight_kg ?? null)
                const rir = parseRir(ex.intensity_note)
                const rest = ex.rest_sec ?? 90
                return (
                  <div key={`${ex.exercise_variant_id}-${exIdx}`} className="rounded-lg border border-border p-4">
                    <div className="mb-2 flex items-start justify-between gap-3">
                      <div>
                        <Text variant="body" className="font-semibold">
                          {ex.exercise_name}
                        </Text>
                        <div className="mt-1 flex flex-wrap gap-1.5">
                          <Badge tone="outline">
                            план: {ex.sets} × {ex.reps}
                          </Badge>
                          {rir !== null ? <Badge tone="neutral">RIR {rir}</Badge> : null}
                          <Badge tone="neutral">отдых {rest} с</Badge>
                        </div>
                      </div>
                      <Button
                        variant="ghost"
                        size="sm"
                        leadingIcon={<IconClock size={14} />}
                        onClick={() => setTimer({ active: true, remaining: rest, label: ex.exercise_name })}
                      >
                        Отдых
                      </Button>
                    </div>

                    <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3">
                      <label className="flex flex-col gap-1">
                        <Text variant="caption" as="span">
                          Подходов
                        </Text>
                        <input
                          type="number"
                          min={0}
                          max={20}
                          value={e.sets_done}
                          onChange={(ev) =>
                            updateEntry(ex.exercise_variant_id, { sets_done: Number(ev.target.value) })
                          }
                          className={fieldClass}
                        />
                      </label>
                      <label className="flex flex-col gap-1">
                        <Text variant="caption" as="span">
                          Повторы
                        </Text>
                        <input
                          value={e.reps_done}
                          onChange={(ev) =>
                            updateEntry(ex.exercise_variant_id, { reps_done: ev.target.value })
                          }
                          placeholder="10-10-8"
                          className={fieldClass}
                        />
                      </label>
                      <label className="flex flex-col gap-1">
                        <Text variant="caption" as="span">
                          Вес, кг
                        </Text>
                        <input
                          type="number"
                          step={0.5}
                          min={0}
                          value={e.weight_kg}
                          onChange={(ev) =>
                            updateEntry(ex.exercise_variant_id, { weight_kg: ev.target.value })
                          }
                          placeholder="—"
                          className={fieldClass}
                        />
                      </label>
                    </div>

                    <label className="mt-2 flex flex-col gap-1">
                      <Text variant="caption" as="span">
                        Заметка (опционально)
                      </Text>
                      <input
                        value={e.notes}
                        onChange={(ev) => updateEntry(ex.exercise_variant_id, { notes: ev.target.value })}
                        placeholder="Тяжело дался последний подход"
                        className={fieldClass}
                      />
                    </label>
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
