import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import {
  createExercise,
  getCurrentUser,
  getExercise,
  getExercises,
  logout,
  updateExerciseCard,
} from '../api'
import type { Exercise } from '../api'
import { AppShell, EmptyState, Spinner } from '../components/AppShell'
import { InlineAlert, ToastStack } from '../components/Toast'
import { useToast } from '../components/useToast'
import { IconArrowLeft, IconCheck, IconEdit, IconInfo } from '../components/icons'
import {
  equipmentLabel,
  levelLabel,
  muscleLabel,
  patternLabel,
} from '../lib/content'

type Mode = 'view' | 'create' | 'edit'

interface ExerciseForm {
  name: string
  description: string
  primary_muscles: string
  secondary_muscles: string
  equipment: string
  movement_pattern: string
  difficulty_level: string
  contraindications: string
}

const EMPTY_FORM: ExerciseForm = {
  name: '',
  description: '',
  primary_muscles: '',
  secondary_muscles: '',
  equipment: '',
  movement_pattern: '',
  difficulty_level: 'beginner',
  contraindications: '',
}

const LEVELS = ['beginner', 'intermediate', 'advanced']
const PATTERNS = [
  'squat',
  'hinge',
  'lunge',
  'horizontal_push',
  'vertical_push',
  'horizontal_pull',
  'vertical_pull',
  'fly',
  'curl',
  'extension',
  'crunch',
  'plank',
  'rotation',
  'calf_raise',
  'shrug',
  'carry',
  'isolation',
]

function splitList(value: string): string[] {
  return value
    .split(/[,;]/)
    .map((item) => item.trim())
    .filter(Boolean)
}

export default function ExerciseDetail() {
  const { exerciseId } = useParams<{ exerciseId: string }>()
  const navigate = useNavigate()
  const [toasts, toast] = useToast()
  const [user] = useState(() => getCurrentUser())
  const isNew = exerciseId === 'new'
  const numericId = !isNew && exerciseId ? Number(exerciseId) : null

  const [exercise, setExercise] = useState<Exercise | null>(null)
  const [isLoading, setIsLoading] = useState(!isNew)
  const [error, setError] = useState<string | null>(null)
  const [mode, setMode] = useState<Mode>(isNew ? 'create' : 'view')
  const [form, setForm] = useState<ExerciseForm>(EMPTY_FORM)
  const [isSaving, setIsSaving] = useState(false)
  const [related, setRelated] = useState<Exercise[]>([])
  const [formError, setFormError] = useState<string | null>(null)

  useEffect(() => {
    if (!user) {
      navigate('/', { replace: true })
      return
    }
    if (!numericId) return
    let cancelled = false
    // Старт загрузки откладываем: синхронный setState в эффекте даёт
    // лишний каскадный рендер (правило React 19).
    const task = window.setTimeout(() => {
      if (cancelled) return
      setError(null)
      getExercise(numericId)
        .then((found) => {
          if (cancelled) return
          setExercise(found)
          setForm({
            name: found.name,
            description: found.description ?? '',
            primary_muscles: found.primary_muscles.join(', '),
            equipment: found.equipment.join(', '),
            movement_pattern: found.movement_pattern ?? '',
            difficulty_level: found.difficulty_level ?? 'beginner',
            contraindications: found.contraindications.join(', '),
            secondary_muscles: String(
              (found.variant_context as { secondary_muscles?: string[] } | undefined)
                ?.secondary_muscles?.join(', ') ?? ''
            ),
          })
        })
        .catch(() => {
          if (!cancelled) setError('Не удалось загрузить упражнение')
        })
        .finally(() => {
          if (!cancelled) setIsLoading(false)
        })
    }, 0)
    return () => {
      cancelled = true
      window.clearTimeout(task)
    }
  }, [numericId, user, navigate])

  useEffect(() => {
    const group = exercise?.primary_muscles[0]
    if (!exercise || !group) return
    let cancelled = false
    const timer = window.setTimeout(() => {
      if (cancelled) return
      getExercises({ q: group, limit: 8 })
        .then((list) => {
          if (!cancelled) {
            setRelated(list.filter((item) => item.id !== exercise.id).slice(0, 6))
          }
        })
        .catch(() => undefined)
    }, 0)
    return () => {
      cancelled = true
      window.clearTimeout(timer)
    }
  }, [exercise])

  const validate = (): string | null => {
    if (form.name.trim().length < 3) return 'Название короче 3 символов'
    if (splitList(form.primary_muscles).length === 0) return 'Укажите хотя бы одну группу мышц'
    if (splitList(form.equipment).length === 0) return 'Укажите хотя бы один инвентарь'
    return null
  }

  const save = async () => {
    const validation = validate()
    if (validation) {
      setFormError(validation)
      return
    }
    setFormError(null)
    setIsSaving(true)
    try {
      const payload = {
        name: form.name.trim(),
        description: form.description.trim(),
        primary_muscles: splitList(form.primary_muscles),
        equipment: splitList(form.equipment),
        movement_pattern: form.movement_pattern || null,
        difficulty_level: form.difficulty_level,
        contraindications: splitList(form.contraindications),
        variant_context: {
          secondary_muscles: splitList(form.secondary_muscles),
          source: 'trainer_manual',
        },
        is_canonical: true,
        canonical_exercise_id: null,
      }
      if (isNew) {
        const created = (await createExercise(payload)) as { id: number }
        toast.success('Упражнение добавлено в каталог')
        navigate(`/dashboard/trainer/exercises/${created.id}`, { replace: true })
      } else if (numericId !== null) {
        const updated = await updateExerciseCard(numericId, payload)
        setExercise(updated)
        setMode('view')
        toast.success('Карточка упражнения обновлена')
      }
    } catch {
      toast.error('Не удалось сохранить упражнение')
    } finally {
      setIsSaving(false)
    }
  }

  const handleLogout = () => {
    logout()
    navigate('/', { replace: true })
  }

  if (!user) return null

  const title = isNew ? 'Новое упражнение' : exercise?.name ?? 'Упражнение'

  return (
    <>
      <AppShell
        title={title}
        subtitle={isNew ? 'Добавление в каталог тренера' : mode === 'edit' ? 'Редактирование карточки' : 'Карточка упражнения'}
        role="trainer"
        userName={user.full_name}
        onLogout={handleLogout}
        actions={
          <button
            type="button"
            onClick={() => navigate('/dashboard/trainer')}
            className="btn-secondary btn-sm"
          >
            <IconArrowLeft size={14} />
            К библиотеке
          </button>
        }
      >
        <ToastStack messages={toasts} onDismiss={toast.dismiss} />

        {error ? (
          <div className="space-y-3">
            <InlineAlert tone="error">{error}</InlineAlert>
            <button type="button" className="btn-secondary" onClick={() => navigate('/dashboard/trainer')}>
              К библиотеке
            </button>
          </div>
        ) : isLoading ? (
          <Spinner label="Загружаем упражнение…" />
        ) : !isNew && !exercise ? (
          <EmptyState title="Упражнение не найдено" />
        ) : mode === 'view' && exercise ? (
          <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
            <div className="space-y-4">
              <div className="card p-5">
                <div className="flex items-start justify-between gap-4">
                  <div>
                    <h2 className="font-display text-xl font-extrabold text-slate-900">{exercise.name}</h2>
                    <p className="mt-1 text-sm text-slate-500">{patternLabel(exercise.movement_pattern)}</p>
                  </div>
                  <button type="button" className="btn-secondary btn-sm" onClick={() => setMode('edit')}>
                    <IconEdit size={14} />
                    Редактировать
                  </button>
                </div>

                <div className="mt-4 flex flex-wrap gap-1.5">
                  <span className="chip">{levelLabel(exercise.difficulty_level)}</span>
                  {exercise.primary_muscles.map((muscle) => (
                    <span key={muscle} className="chip border-emerald-200 bg-emerald-50 text-emerald-700">
                      {muscleLabel(muscle)}
                    </span>
                  ))}
                  {exercise.equipment.map((item) => (
                    <span key={item} className="chip">
                      {equipmentLabel(item) || item}
                    </span>
                  ))}
                </div>

                {exercise.description ? (
                  <p className="mt-4 whitespace-pre-line text-sm leading-relaxed text-slate-600">
                    {exercise.description}
                  </p>
                ) : (
                  <p className="mt-4 text-sm text-slate-400">Описание не заполнено.</p>
                )}
              </div>

              <div className="card p-5">
                <h3 className="font-display text-base font-bold text-slate-900">Мышцы</h3>
                <div className="mt-3 grid gap-4 sm:grid-cols-2">
                  <div>
                    <p className="label">Основные</p>
                    <ul className="space-y-1 text-sm text-slate-700">
                      {exercise.primary_muscles.length === 0 ? <li className="text-slate-400">—</li> : null}
                      {exercise.primary_muscles.map((muscle) => (
                        <li key={muscle} className="flex items-center gap-2">
                          <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
                          {muscleLabel(muscle)}
                        </li>
                      ))}
                    </ul>
                  </div>
                  <div>
                    <p className="label">Дополнительно</p>
                    <ul className="space-y-1 text-sm text-slate-700">
                      {exercise.contraindications.length > 0 ? null : (
                        <li className="text-slate-400">—</li>
                      )}
                      {exercise.contraindications.map((contra) => (
                        <li key={contra} className="flex items-center gap-2 text-rose-600">
                          <span className="h-1.5 w-1.5 rounded-full bg-rose-400" />
                          {contra}
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
              </div>
            </div>

            <aside className="space-y-4">
              <div className="card p-4">
                <p className="label">Параметры</p>
                <dl className="space-y-2 text-sm">
                  <Row label="ID" value={`#${exercise.id}`} />
                  <Row label="Паттерн" value={patternLabel(exercise.movement_pattern)} />
                  <Row label="Уровень" value={levelLabel(exercise.difficulty_level)} />
                  <Row label="Канон" value={exercise.is_canonical ? 'Да' : 'Вариант'} />
                </dl>
              </div>

              {related.length > 0 ? (
                <div className="card p-4">
                  <p className="mb-2 label">Похожие упражнения</p>
                  <ul className="space-y-1.5">
                    {related.map((item) => (
                      <li key={item.id}>
                        <button
                          type="button"
                          onClick={() => navigate(`/dashboard/trainer/exercises/${item.id}`)}
                          className="w-full rounded-lg px-2 py-1.5 text-left text-sm font-medium text-slate-700 transition hover:bg-slate-100"
                        >
                          {item.name}
                        </button>
                      </li>
                    ))}
                  </ul>
                </div>
              ) : null}

              <div className="card-muted p-4 text-xs text-slate-500">
                <p className="mb-1 flex items-center gap-1.5 font-semibold text-slate-700">
                  <IconInfo size={14} />
                  О карточке
                </p>
                Каталог используется агентом при генерации планов. Изменения помечаются источником
                «trainer_manual».
              </div>
            </aside>
          </div>
        ) : (
          <div className="card max-w-3xl p-5">
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="sm:col-span-2">
                <label className="label" htmlFor="name">
                  Название
                </label>
                <input
                  id="name"
                  className="input"
                  value={form.name}
                  onChange={(event) => setForm({ ...form, name: event.target.value })}
                  placeholder="Например: Жим штанги лёжа"
                />
              </div>
              <div className="sm:col-span-2">
                <label className="label" htmlFor="description">
                  Описание и техника
                </label>
                <textarea
                  id="description"
                  rows={4}
                  className="input resize-none"
                  value={form.description}
                  onChange={(event) => setForm({ ...form, description: event.target.value })}
                />
              </div>
              <div>
                <label className="label" htmlFor="primary">
                  Основные мышцы (через запятую)
                </label>
                <input
                  id="primary"
                  className="input"
                  value={form.primary_muscles}
                  onChange={(event) => setForm({ ...form, primary_muscles: event.target.value })}
                  placeholder="chest, triceps"
                />
              </div>
              <div>
                <label className="label" htmlFor="secondary">
                  Дополнительные мышцы
                </label>
                <input
                  id="secondary"
                  className="input"
                  value={form.secondary_muscles}
                  onChange={(event) => setForm({ ...form, secondary_muscles: event.target.value })}
                  placeholder="shoulders"
                />
              </div>
              <div>
                <label className="label" htmlFor="equipment">
                  Инвентарь
                </label>
                <input
                  id="equipment"
                  className="input"
                  value={form.equipment}
                  onChange={(event) => setForm({ ...form, equipment: event.target.value })}
                  placeholder="barbell, bench"
                />
              </div>
              <div>
                <label className="label" htmlFor="pattern">
                  Паттерн движения
                </label>
                <select
                  id="pattern"
                  className="input"
                  value={form.movement_pattern}
                  onChange={(event) => setForm({ ...form, movement_pattern: event.target.value })}
                >
                  <option value="">— не указан —</option>
                  {PATTERNS.map((pattern) => (
                    <option key={pattern} value={pattern}>
                      {patternLabel(pattern)}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="label" htmlFor="level">
                  Уровень
                </label>
                <select
                  id="level"
                  className="input"
                  value={form.difficulty_level}
                  onChange={(event) => setForm({ ...form, difficulty_level: event.target.value })}
                >
                  {LEVELS.map((level) => (
                    <option key={level} value={level}>
                      {levelLabel(level)}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="label" htmlFor="contra">
                  Противопоказания
                </label>
                <input
                  id="contra"
                  className="input"
                  value={form.contraindications}
                  onChange={(event) => setForm({ ...form, contraindications: event.target.value })}
                  placeholder="shoulder_impingement"
                />
              </div>
            </div>

            {formError ? (
              <div className="mt-4">
                <InlineAlert tone="error">{formError}</InlineAlert>
              </div>
            ) : null}

            <div className="mt-5 flex justify-end gap-2">
              <button
                type="button"
                className="btn-secondary"
                onClick={() => (isNew ? navigate('/dashboard/trainer') : setMode('view'))}
              >
                Отмена
              </button>
              <button type="button" className="btn-primary" onClick={save} disabled={isSaving}>
                <IconCheck size={15} />
                {isSaving ? 'Сохраняем…' : isNew ? 'Добавить упражнение' : 'Сохранить'}
              </button>
            </div>
          </div>
        )}
      </AppShell>
    </>
  )
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between gap-2">
      <dt className="text-slate-500">{label}</dt>
      <dd className="font-semibold text-slate-800">{value}</dd>
    </div>
  )
}
