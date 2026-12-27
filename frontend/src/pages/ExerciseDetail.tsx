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
import { AppShell } from '../components/AppShell'
import { ToastStack } from '../components/Toast'
import { useToast } from '../components/useToast'
import {
  Alert,
  Badge,
  Button,
  Card,
  EmptyState,
  Input,
  Select,
  Spinner,
  Text,
  Textarea,
} from '../components/ui'
import { IconArrowLeft, IconEdit, IconInfo } from '../components/icons'
import { equipmentLabel, levelLabel, muscleLabel, patternLabel } from '../lib/content'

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
          if (!cancelled) setRelated(list.filter((item) => item.id !== exercise.id).slice(0, 6))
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

  const handleLogout = async () => {
    // Сервер отзывает refresh-сессию; переход — после ответа.
    await logout()
    navigate('/', { replace: true })
  }

  if (!user) return null

  const title = isNew ? 'Новое упражнение' : exercise?.name ?? 'Упражнение'

  return (
    <>
      <AppShell
        title={title}
        subtitle={
          isNew
            ? 'Добавление в каталог тренера'
            : mode === 'edit'
              ? 'Редактирование карточки'
              : 'Карточка упражнения'
        }
        role="trainer"
        userName={user.full_name}
        onLogout={handleLogout}
        actions={
          <Button
            variant="outline"
            size="sm"
            leadingIcon={<IconArrowLeft size={14} />}
            onClick={() => navigate('/dashboard/trainer')}
          >
            К библиотеке
          </Button>
        }
      >
        <ToastStack messages={toasts} onDismiss={toast.dismiss} />

        {error ? (
          <div className="space-y-3">
            <Alert tone="error">{error}</Alert>
            <Button variant="outline" onClick={() => navigate('/dashboard/trainer')}>
              К библиотеке
            </Button>
          </div>
        ) : isLoading ? (
          <Spinner label="Загружаем упражнение…" />
        ) : !isNew && !exercise ? (
          <EmptyState title="Упражнение не найдено" />
        ) : mode === 'view' && exercise ? (
          <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
            <div className="space-y-4">
              <Card className="p-5">
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div className="min-w-0">
                    <Text as="h2" variant="display-sm">
                      {exercise.name}
                    </Text>
                    <Text variant="body-sm" className="mt-1">
                      {patternLabel(exercise.movement_pattern)}
                    </Text>
                  </div>
                  <Button
                    variant="outline"
                    size="sm"
                    leadingIcon={<IconEdit size={14} />}
                    onClick={() => setMode('edit')}
                  >
                    Редактировать
                  </Button>
                </div>

                <div className="mt-4 flex flex-wrap gap-1.5">
                  <Badge tone="outline">{levelLabel(exercise.difficulty_level)}</Badge>
                  {exercise.primary_muscles.map((muscle) => (
                    <Badge key={muscle} tone="primary">
                      {muscleLabel(muscle)}
                    </Badge>
                  ))}
                  {exercise.equipment.map((item) => (
                    <Badge key={item} tone="neutral">
                      {equipmentLabel(item) || item}
                    </Badge>
                  ))}
                </div>

                {exercise.description ? (
                  <Text variant="body" className="mt-4 whitespace-pre-line leading-relaxed">
                    {exercise.description}
                  </Text>
                ) : (
                  <Text variant="body-sm" className="mt-4">
                    Описание не заполнено.
                  </Text>
                )}
              </Card>

              <Card className="p-5">
                <Text as="h3" variant="heading">
                  Мышцы
                </Text>
                <div className="mt-3 grid gap-4 sm:grid-cols-2">
                  <div>
                    <Text variant="caption" className="mb-1 block uppercase tracking-wide">
                      Основные
                    </Text>
                    <ul className="space-y-1">
                      {exercise.primary_muscles.length === 0 ? (
                        <li>
                          <Text variant="body-sm">—</Text>
                        </li>
                      ) : null}
                      {exercise.primary_muscles.map((muscle) => (
                        <li key={muscle} className="flex items-center gap-2">
                          <span className="h-1.5 w-1.5 rounded-full bg-primary" />
                          <Text variant="body">{muscleLabel(muscle)}</Text>
                        </li>
                      ))}
                    </ul>
                  </div>
                  <div>
                    <Text variant="caption" className="mb-1 block uppercase tracking-wide">
                      Противопоказания
                    </Text>
                    <ul className="space-y-1">
                      {exercise.contraindications.length === 0 ? (
                        <li>
                          <Text variant="body-sm">—</Text>
                        </li>
                      ) : null}
                      {exercise.contraindications.map((contra) => (
                        <li key={contra} className="flex items-center gap-2">
                          <span className="h-1.5 w-1.5 rounded-full bg-danger" />
                          <Text variant="body" className="text-danger">
                            {contra}
                          </Text>
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
              </Card>
            </div>

            <aside className="space-y-4">
              <Card className="p-4">
                <Text variant="caption" className="mb-2 block uppercase tracking-wide">
                  Параметры
                </Text>
                <dl className="space-y-2">
                  <Row label="ID" value={`#${exercise.id}`} />
                  <Row label="Паттерн" value={patternLabel(exercise.movement_pattern)} />
                  <Row label="Уровень" value={levelLabel(exercise.difficulty_level)} />
                  <Row label="Канон" value={exercise.is_canonical ? 'Да' : 'Вариант'} />
                </dl>
              </Card>

              {related.length > 0 ? (
                <Card className="p-4">
                  <Text variant="caption" className="mb-2 block uppercase tracking-wide">
                    Похожие упражнения
                  </Text>
                  <ul className="space-y-1.5">
                    {related.map((item) => (
                      <li key={item.id}>
                        <button
                          type="button"
                          onClick={() => navigate(`/dashboard/trainer/exercises/${item.id}`)}
                          className="w-full rounded-md px-2 py-1.5 text-left transition hover:bg-muted"
                        >
                          <Text variant="body" className="font-medium">
                            {item.name}
                          </Text>
                        </button>
                      </li>
                    ))}
                  </ul>
                </Card>
              ) : null}

              <Card variant="muted" className="p-4">
                <Text variant="caption" className="mb-1 flex items-center gap-1.5 font-semibold text-foreground">
                  <IconInfo size={14} />
                  О карточке
                </Text>
                <Text variant="caption">
                  Каталог используется агентом при генерации планов. Изменения помечаются источником
                  «trainer_manual».
                </Text>
              </Card>
            </aside>
          </div>
        ) : (
          <Card className="max-w-3xl p-5">
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="sm:col-span-2">
                <Input
                  label="Название"
                  value={form.name}
                  onChange={(event) => setForm({ ...form, name: event.target.value })}
                  placeholder="Например: Жим штанги лёжа"
                />
              </div>
              <div className="sm:col-span-2">
                <Textarea
                  label="Описание и техника"
                  rows={4}
                  value={form.description}
                  onChange={(event) => setForm({ ...form, description: event.target.value })}
                />
              </div>
              <Input
                label="Основные мышцы (через запятую)"
                value={form.primary_muscles}
                onChange={(event) => setForm({ ...form, primary_muscles: event.target.value })}
                placeholder="chest, triceps"
              />
              <Input
                label="Дополнительные мышцы"
                value={form.secondary_muscles}
                onChange={(event) => setForm({ ...form, secondary_muscles: event.target.value })}
                placeholder="shoulders"
              />
              <Input
                label="Инвентарь"
                value={form.equipment}
                onChange={(event) => setForm({ ...form, equipment: event.target.value })}
                placeholder="barbell, bench"
              />
              <Select
                label="Паттерн движения"
                value={form.movement_pattern}
                onChange={(event) => setForm({ ...form, movement_pattern: event.target.value })}
              >
                <option value="">— не указан —</option>
                {PATTERNS.map((pattern) => (
                  <option key={pattern} value={pattern}>
                    {patternLabel(pattern)}
                  </option>
                ))}
              </Select>
              <Select
                label="Уровень"
                value={form.difficulty_level}
                onChange={(event) => setForm({ ...form, difficulty_level: event.target.value })}
              >
                {LEVELS.map((level) => (
                  <option key={level} value={level}>
                    {levelLabel(level)}
                  </option>
                ))}
              </Select>
              <Input
                label="Противопоказания"
                value={form.contraindications}
                onChange={(event) => setForm({ ...form, contraindications: event.target.value })}
                placeholder="shoulder_impingement"
              />
            </div>

            {formError ? (
              <div className="mt-4">
                <Alert tone="error">{formError}</Alert>
              </div>
            ) : null}

            <div className="mt-5 flex justify-end gap-2">
              <Button
                variant="outline"
                onClick={() => (isNew ? navigate('/dashboard/trainer') : setMode('view'))}
              >
                Отмена
              </Button>
              <Button onClick={save} loading={isSaving}>
                {isNew ? 'Добавить упражнение' : 'Сохранить'}
              </Button>
            </div>
          </Card>
        )}
      </AppShell>
    </>
  )
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-2">
      <Text as="dt" variant="body-sm">
        {label}
      </Text>
      <Text as="dd" variant="body" className="font-semibold">
        {value}
      </Text>
    </div>
  )
}
