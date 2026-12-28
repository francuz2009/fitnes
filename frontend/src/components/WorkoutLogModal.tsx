import { useEffect, useRef, useState } from 'react'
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

const initialEntry = (_sets: number | null, reps: string | null, weight: number | null): EntryState => ({
  sets_done: 0,
  reps_done: reps ?? '',
  weight_kg: weight !== null && weight !== undefined ? String(weight) : '',
  notes: '',
})

interface RestTimer {
  deadline: number
  label: string
}

const weightKey = (planId: number, variantId: number) => 'fitness:workout-weight:' + planId + ':' + variantId

function previousWeight(planId: number | null, variantId: number): string | null {
  if (planId === null || typeof window === 'undefined') return null
  try {
    return window.localStorage.getItem(weightKey(planId, variantId))
  } catch {
    return null
  }
}

function rememberWeight(planId: number, variantId: number, weight: string) {
  try {
    const key = weightKey(planId, variantId)
    if (weight) window.localStorage.setItem(key, weight)
    else window.localStorage.removeItem(key)
  } catch {
    // Запись тренировки не зависит от доступности локального хранилища.
  }
}

function playRestSignal(context: AudioContext | null) {
  if (!context || context.state !== 'running') return
  const oscillator = context.createOscillator()
  const gain = context.createGain()
  const time = context.currentTime
  oscillator.frequency.value = 740
  gain.gain.setValueAtTime(0.08, time)
  gain.gain.exponentialRampToValueAtTime(0.001, time + 0.35)
  oscillator.connect(gain)
  gain.connect(context.destination)
  oscillator.start(time)
  oscillator.stop(time + 0.35)
}

/** Журнал фактического выполнения: подходы, повторы, веса и таймер отдыха. */
export function WorkoutLogModal({ open, planId, day, onClose, onSaved }: Props) {
  const [toasts, toast] = useToast()
  const [entries, setEntries] = useState<Record<number, EntryState>>({})
  const [isSaving, setIsSaving] = useState(false)
  const [timer, setTimer] = useState<RestTimer | null>(null)
  const [now, setNow] = useState(0)
  const [finishedRest, setFinishedRest] = useState<string | null>(null)
  const [soundOn, setSoundOn] = useState(false)
  const audioRef = useRef<AudioContext | null>(null)

  const enableAudio = () => {
    try {
      if (!audioRef.current && typeof AudioContext !== 'undefined') audioRef.current = new AudioContext()
      void audioRef.current?.resume().catch(() => {})
    } catch {
      // Звук необязателен и может быть недоступен в браузере.
    }
  }

  useEffect(() => () => {
    void audioRef.current?.close().catch(() => {})
    audioRef.current = null
  }, [])

  // При открытии другого дня стартовые значения пересчитываются во время рендера
  // (паттерн «adjust state when props change»), без setState в эффекте.
  const currentKey = open && day ? String(planId) + ':' + String(day.index) : null
  const [loadedKey, setLoadedKey] = useState<string | null>(null)
  if (currentKey !== loadedKey) {
    setLoadedKey(currentKey)
    if (open && day) {
      const init: Record<number, EntryState> = {}
      for (const ex of day.exercises) {
        const entry = initialEntry(ex.sets, ex.reps, ex.weight_kg ?? null)
        const previous = previousWeight(planId, ex.exercise_variant_id)
        init[ex.exercise_variant_id] = previous === null ? entry : { ...entry, weight_kg: previous }
      }
      setEntries(init)
    }
    setTimer(null)
    setFinishedRest(null)
  }

  useEffect(() => {
    if (!timer) return
    let finished = false
    const tick = () => {
      if (finished) return
      const current = Date.now()
      setNow(current)
      if (current < timer.deadline) return
      finished = true
      setTimer(null)
      setFinishedRest(timer.label)
      if (soundOn) playRestSignal(audioRef.current)
    }
    const interval = window.setInterval(tick, 250)
    document.addEventListener('visibilitychange', tick)
    return () => {
      window.clearInterval(interval)
      document.removeEventListener('visibilitychange', tick)
    }
  }, [timer, soundOn])

  const handleStartRest = (seconds: number, label: string) => {
    const current = Date.now()
    if (soundOn) enableAudio()
    setNow(current)
    setFinishedRest(null)
    setTimer({ deadline: current + Math.max(0, seconds) * 1000, label })
  }

  const remaining = timer ? Math.max(0, Math.ceil((timer.deadline - now) / 1000)) : 0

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
        entries: day.exercises.filter((ex) => (entries[ex.exercise_variant_id]?.sets_done ?? 0) > 0).map((ex) => {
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
      for (const ex of day.exercises) {
        const entry = entries[ex.exercise_variant_id]
        if (entry && entry.sets_done > 0) rememberWeight(planId, ex.exercise_variant_id, entry.weight_kg)
      }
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
            <Button leadingIcon={<IconCheck size={15} />} onClick={save} loading={isSaving} disabled={totalDone === 0}>
              {`Завершить (${totalDone}/${totalPlanned} сетов)`}
            </Button>
          </>
        }
      >
        {!day ? null : (
          <div className="space-y-4">
            <label className="flex items-center gap-2 text-sm text-muted-foreground">
              <input
                type="checkbox"
                checked={soundOn}
                onChange={(event) => {
                  setSoundOn(event.target.checked)
                  if (event.target.checked) enableAudio()
                }}
              />
              Звук по окончании отдыха
            </label>
            {finishedRest ? (
              <Alert tone="success" title="Отдых завершён">
                {finishedRest} · Можно продолжать
                <Button variant="ghost" size="sm" onClick={() => setFinishedRest(null)}>Скрыть</Button>
              </Alert>
            ) : null}
            {timer ? (
              <Alert tone="success">
                <div className="flex items-center gap-3">
                  <IconClock size={18} />
                  <div className="flex-1">
                    <Text variant="body" className="font-semibold">
                      Отдых {remaining} с · {timer.label}
                    </Text>
                    <Text variant="caption">Следующий подход — после сигнала</Text>
                  </div>
                  <Button variant="outline" size="sm" onClick={() => setTimer(null)}>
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
                        onClick={() => handleStartRest(rest, ex.exercise_name)}
                      >
                        Отдых
                      </Button>
                    </div>

                    <div className="mt-3 flex flex-wrap items-end gap-3">
                      <label className="flex min-w-0 flex-1 flex-col gap-1">
                        <Text variant="caption" as="span">Вес, кг</Text>
                        <input
                          type="number"
                          step={0.5}
                          min={0}
                          value={e.weight_kg}
                          onChange={(ev) => updateEntry(ex.exercise_variant_id, { weight_kg: ev.target.value })}
                          placeholder="—"
                          className={fieldClass}
                        />
                      </label>
                      <Button
                        variant={e.sets_done > 0 ? 'secondary' : 'primary'}
                        leadingIcon={<IconCheck size={16} />}
                        onClick={() => updateEntry(ex.exercise_variant_id, { sets_done: e.sets_done > 0 ? 0 : (ex.sets ?? 1) })}
                      >
                        {e.sets_done > 0 ? 'Отмечено · ' + e.sets_done : 'Выполнено'}
                      </Button>
                    </div>
                    <details className="mt-3">
                      <summary className="cursor-pointer text-sm font-medium text-primary">Подробнее</summary>
                      <div className="mt-2 grid grid-cols-2 gap-2">
                        <label className="flex min-w-0 flex-col gap-1">
                          <Text variant="caption" as="span">Подходов</Text>
                          <input
                            type="number"
                            min={0}
                            max={20}
                            value={e.sets_done}
                            onChange={(ev) => updateEntry(ex.exercise_variant_id, { sets_done: Math.max(0, Math.min(20, Number(ev.target.value))) })}
                            className={fieldClass}
                          />
                        </label>
                        <label className="flex min-w-0 flex-col gap-1">
                          <Text variant="caption" as="span">Повторы</Text>
                          <input
                            value={e.reps_done}
                            onChange={(ev) => updateEntry(ex.exercise_variant_id, { reps_done: ev.target.value })}
                            placeholder="10-10-8"
                            className={fieldClass}
                          />
                        </label>
                      </div>
                      <label className="mt-2 flex flex-col gap-1">
                        <Text variant="caption" as="span">Заметка (опционально)</Text>
                        <input
                          value={e.notes}
                          onChange={(ev) => updateEntry(ex.exercise_variant_id, { notes: ev.target.value })}
                          placeholder="Тяжело дался последний подход"
                          className={fieldClass}
                        />
                      </label>
                    </details>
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
