import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  checkTaskStatus,
  generatePlan,
  getPlansForClient,
  getTrainerClients,
  getExercises,
  logout,
  getCurrentUser,
} from '../api'
import type { Client, Exercise, PlanPeriod, PlanSummary } from '../api'
import { AppShell, EmptyState, Modal, Spinner } from '../components/AppShell'
import { ToastStack } from '../components/Toast'
import { useToast } from '../components/useToast'
import {
  IconCalendar,
  IconChevronRight,
  IconClipboard,
  IconDumbbell,
  IconPencil,
  IconPlus,
  IconSearch,
  IconSparkles,
  IconTrending,
  IconUsers,
} from '../components/icons'
import { formatDate, statusMeta } from '../lib/plan'
import { levelLabel, muscleLabel } from '../lib/content'
import { groupPlansByMesocycle } from '../lib/plan'
import { MesocycleGroup } from '../components/MesocycleGroup'

const EXERCISES_PAGE_SIZE = 60

export default function TrainerDashboard() {
  const navigate = useNavigate()
  const [user] = useState(() => getCurrentUser())
  const [toasts, toast] = useToast()

  const [tab, setTab] = useState<'clients' | 'exercises'>('clients')
  const [clients, setClients] = useState<Client[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [search, setSearch] = useState('')

  const [expandedClient, setExpandedClient] = useState<number | null>(null)
  const [plans, setPlans] = useState<PlanSummary[]>([])
  const [plansLoading, setPlansLoading] = useState(false)

  const [generateFor, setGenerateFor] = useState<Client | null>(null)
  const [generatingClientId, setGeneratingClientId] = useState<number | null>(
    null
  )

  const [exercises, setExercises] = useState<Exercise[]>([])
  const [exercisesLoading, setExercisesLoading] = useState(false)
  const [exercisesError, setExercisesError] = useState(false)
  const [exerciseQuery, setExerciseQuery] = useState('')
  const [hasMoreExercises, setHasMoreExercises] = useState(false)

  const handleLogout = () => {
    logout()
    navigate('/', { replace: true })
  }

  useEffect(() => {
    if (!user) {
      navigate('/', { replace: true })
      return
    }
    let cancelled = false
    getTrainerClients()
      .then((list) => {
        if (!cancelled) setClients(list)
      })
      .catch(() => toast.error('Не удалось загрузить клиентов'))
      .finally(() => {
        if (!cancelled) setIsLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [user, navigate, toast])

  useEffect(() => {
    if (tab !== 'exercises' || exercises.length > 0) return
    let cancelled = false
    // Состояние загрузки ставится в отложенной задаче: синхронный setState
    // в эффекте вызывает лишний каскадный рендер.
    const task = window.setTimeout(() => {
      if (cancelled) return
      setExercisesLoading(true)
      getExercises({ limit: EXERCISES_PAGE_SIZE })
        .then((page) => {
          if (cancelled) return
          setExercises(page)
          setHasMoreExercises(page.length === EXERCISES_PAGE_SIZE)
        })
        .catch(() => {
          if (!cancelled) setExercisesError(true)
        })
        .finally(() => {
          if (!cancelled) setExercisesLoading(false)
        })
    }, 0)
    return () => {
      cancelled = true
      window.clearTimeout(task)
    }
  }, [tab, exercises.length])

  const filteredClients = useMemo(() => {
    const query = search.trim().toLowerCase()
    if (!query) return clients
    return clients.filter(
      (client) =>
        client.full_name.toLowerCase().includes(query) ||
        client.email.toLowerCase().includes(query)
    )
  }, [clients, search])

  const visibleExercises = useMemo(() => {
    const query = exerciseQuery.trim().toLowerCase()
    if (!query) return exercises
    return exercises.filter(
      (exercise) =>
        exercise.name.toLowerCase().includes(query) ||
        exercise.primary_muscles.some((muscle) =>
          muscle.toLowerCase().includes(query)
        )
    )
  }, [exercises, exerciseQuery])

  const activeClients = clients.filter(
    (client) => client.weekly_sessions
  ).length

  const openPlans = async (clientId: number) => {
    if (expandedClient === clientId) {
      setExpandedClient(null)
      return
    }
    setExpandedClient(clientId)
    setPlansLoading(true)
    try {
      setPlans(await getPlansForClient(clientId))
    } catch {
      toast.error('Не удалось загрузить планы')
    } finally {
      setPlansLoading(false)
    }
  }

  const startGeneration = async (payload: {
    period: PlanPeriod
    focus?: string
    exercise_count?: number
    duration_minutes?: number
    weekly_sessions?: number
  }) => {
    if (!generateFor) return
    const client = generateFor
    setGenerateFor(null)
    setGeneratingClientId(client.id)
    try {
      const { task_id } = await generatePlan({
        client_id: client.id,
        ...payload,
      })
      toast.info(
        payload.period === 'month'
          ? 'Месячный план (4 недели) готовится: следите за прогрессом.'
          : 'Генерация запущена. Это займёт до минуты.'
      )
      const maxAttempts = payload.period === 'month' ? 200 : 60
      let attempts = 0
      const timer = window.setInterval(async () => {
        attempts += 1
        try {
          const status = await checkTaskStatus(task_id)
          if (status.status === 'completed') {
            window.clearInterval(timer)
            setGeneratingClientId(null)
            const count = status.plan_ids?.length ?? 1
            toast.success(
              count > 1
                ? `Готово: ${count} недели плана`
                : 'План успешно создан'
            )
            if (expandedClient === client.id) await openPlans(client.id)
          } else if (status.status === 'failed') {
            window.clearInterval(timer)
            setGeneratingClientId(null)
            toast.error(`Ошибка генерации: ${status.error ?? 'неизвестно'}`)
          } else if (attempts > maxAttempts) {
            window.clearInterval(timer)
            setGeneratingClientId(null)
            toast.warning('Превышено время ожидания. Проверьте планы позже.')
          }
        } catch {
          window.clearInterval(timer)
          setGeneratingClientId(null)
          toast.error('Не удалось получить статус генерации')
        }
      }, 3000)
    } catch {
      setGeneratingClientId(null)
      toast.error('Не удалось запустить генерацию')
    }
  }

  const loadMoreExercises = async () => {
    setExercisesLoading(true)
    try {
      const page = await getExercises({
        limit: EXERCISES_PAGE_SIZE,
        offset: exercises.length,
      })
      setExercises((prev) => [...prev, ...page])
      setHasMoreExercises(page.length === EXERCISES_PAGE_SIZE)
    } catch {
      toast.error('Не удалось загрузить каталог')
    } finally {
      setExercisesLoading(false)
    }
  }

  if (!user) return null

  return (
    <>
      <AppShell
        title="Кабинет тренера"
        subtitle="Клиенты, планы и библиотека упражнений — всё в одном месте."
        role="trainer"
        userName={user.full_name}
        onLogout={handleLogout}
        actions={
          <button
            type="button"
            onClick={() => setTab('exercises')}
            className="btn-secondary btn-sm hidden sm:inline-flex"
          >
            <IconDumbbell size={14} />
            Библиотека
          </button>
        }
      >
        <ToastStack messages={toasts} onDismiss={toast.dismiss} />

        <div className="mb-6 grid gap-3 sm:grid-cols-3">
          <StatCard
            icon={<IconUsers size={18} />}
            label="Клиенты"
            value={clients.length}
            tone="emerald"
          />
          <StatCard
            icon={<IconCalendar size={18} />}
            label="С активной программой"
            value={activeClients}
            tone="sky"
          />
          <StatCard
            icon={<IconTrending size={18} />}
            label="Готовы к планированию"
            value={activeClients}
            tone="violet"
          />
        </div>

        <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center">
          <div className="inline-flex rounded-xl bg-slate-100 p-1">
            {(
              [
                { id: 'clients', label: 'Клиенты', Icon: IconUsers },
                { id: 'exercises', label: 'Библиотека', Icon: IconDumbbell },
              ] as const
            ).map(({ id, label, Icon }) => (
              <button
                key={id}
                type="button"
                onClick={() => setTab(id)}
                className={`flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-semibold transition ${
                  tab === id
                    ? 'bg-white text-slate-900 shadow-sm'
                    : 'text-slate-500 hover:text-slate-700'
                }`}
              >
                <Icon size={15} />
                {label}
              </button>
            ))}
          </div>

          <div className="relative sm:ml-auto sm:w-72">
            <IconSearch
              size={16}
              className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
            />
            <input
              className="input pl-9"
              placeholder={
                tab === 'clients' ? 'Поиск клиента…' : 'Поиск упражнения…'
              }
              value={tab === 'clients' ? search : exerciseQuery}
              onChange={(event) =>
                tab === 'clients'
                  ? setSearch(event.target.value)
                  : setExerciseQuery(event.target.value)
              }
            />
          </div>
        </div>

        {tab === 'clients' ? (
          isLoading ? (
            <Spinner label="Загружаем клиентов…" />
          ) : filteredClients.length === 0 ? (
            <EmptyState
              title="Клиентов пока нет"
              description="Когда клиент зарегистрируется и выберет вас тренером, он появится здесь."
            />
          ) : (
            <div className="grid gap-4 lg:grid-cols-2">
              {filteredClients.map((client) => (
                <article key={client.id} className="card overflow-hidden">
                  <div className="flex items-start gap-3 p-5">
                    <span className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-gradient-to-br from-emerald-100 to-teal-100 text-sm font-bold text-emerald-800">
                      {client.full_name
                        .split(' ')
                        .map((part) => part[0])
                        .join('')
                        .slice(0, 2)
                        .toUpperCase()}
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="truncate font-display text-base font-bold text-slate-900">
                        {client.full_name}
                      </p>
                      <p className="truncate text-xs text-slate-500">
                        {client.email}
                      </p>
                      <div className="mt-2 flex flex-wrap gap-1.5">
                        <span className="chip">
                          {client.fitness_level
                            ? levelLabel(client.fitness_level)
                            : 'Уровень не указан'}
                        </span>
                        <span className="chip">
                          {client.weekly_sessions ?? '—'} трен./нед.
                        </span>
                        {(client.extracted_limitations?.length ?? 0) > 0 ? (
                          <span className="chip border-amber-200 bg-amber-50 text-amber-700">
                            {client.extracted_limitations?.length} огранич.
                          </span>
                        ) : null}
                      </div>
                    </div>
                  </div>

                  <div className="flex gap-2 border-t border-slate-100 px-5 py-3">
                    <button
                      type="button"
                      onClick={() => openPlans(client.id)}
                      className="btn-secondary btn-sm flex-1"
                    >
                      <IconClipboard size={14} />
                      Планы
                    </button>
                    <button
                      type="button"
                      onClick={() => setGenerateFor(client)}
                      disabled={generatingClientId === client.id}
                      className="btn-primary btn-sm flex-1"
                    >
                      <IconSparkles size={14} />
                      {generatingClientId === client.id
                        ? 'Генерация…'
                        : 'Сгенерировать'}
                    </button>
                  </div>

                  {expandedClient === client.id ? (
                    <div className="animate-slide-up border-t border-slate-100 bg-slate-50/70 px-5 py-4">
                      {plansLoading ? (
                        <Spinner label="Загружаем планы…" />
                      ) : plans.length === 0 ? (
                        <p className="text-sm text-slate-500">
                          Планов нет — нажмите «Сгенерировать», чтобы создать
                          первый черновик.
                        </p>
                      ) : (
                        <div className="space-y-2">
                          {groupPlansByMesocycle(plans).map((group, idx) => (
                            <MesocycleGroup
                              key={group.mesocycleId ?? `single-${idx}`}
                              weeks={group.weeks}
                              onOpen={(plan) =>
                                navigate(`/dashboard/trainer/plans/${plan.id}`)
                              }
                            />
                          ))}
                        </div>
                      )}
                    </div>
                  ) : null}
                </article>
              ))}
            </div>
          )
        ) : (
          <section className="space-y-4">
            {exercisesLoading && exercises.length === 0 ? (
              <Spinner label="Загружаем каталог…" />
            ) : exercisesError ? (
              <EmptyState
                title="Не удалось загрузить каталог"
                action={
                  <button
                    type="button"
                    className="btn-secondary btn-sm"
                    onClick={() => setExercisesError(false)}
                  >
                    Повторить
                  </button>
                }
              />
            ) : visibleExercises.length === 0 ? (
              <EmptyState
                title="Ничего не найдено"
                description="Попробуйте другой запрос."
              />
            ) : (
              <>
                <div className="flex justify-end">
                  <button
                    type="button"
                    onClick={() => navigate('/dashboard/trainer/exercises/new')}
                    className="btn-primary btn-sm"
                  >
                    <IconPlus size={14} />
                    Новое упражнение
                  </button>
                </div>
                <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                  {visibleExercises.map((exercise) => (
                    <article
                      key={exercise.id}
                      className="card group flex flex-col p-4 transition hover:border-emerald-300 hover:shadow-md"
                    >
                      <button
                        type="button"
                        onClick={() =>
                          navigate(
                            `/dashboard/trainer/exercises/${exercise.id}`
                          )
                        }
                        className="text-left"
                      >
                        <p className="font-semibold text-slate-900 group-hover:text-emerald-700">
                          {exercise.name}
                        </p>
                      </button>
                      <div className="mt-2 flex flex-wrap gap-1.5">
                        {exercise.primary_muscles.slice(0, 3).map((muscle) => (
                          <span key={muscle} className="chip">
                            {muscleLabel(muscle)}
                          </span>
                        ))}
                        {exercise.difficulty_level ? (
                          <span className="chip border-slate-200 bg-slate-50 text-slate-500">
                            {levelLabel(exercise.difficulty_level)}
                          </span>
                        ) : null}
                      </div>
                      {exercise.equipment.length > 0 ? (
                        <p className="mt-2 text-xs text-slate-500">
                          {exercise.equipment.join(' · ')}
                        </p>
                      ) : null}
                      <button
                        type="button"
                        onClick={() =>
                          navigate(
                            `/dashboard/trainer/exercises/${exercise.id}`
                          )
                        }
                        className="btn-secondary btn-sm mt-3 self-start"
                      >
                        <IconPencil size={13} />
                        Открыть
                      </button>
                    </article>
                  ))}
                </div>
                {hasMoreExercises && !exerciseQuery ? (
                  <div className="text-center">
                    <button
                      type="button"
                      className="btn-secondary"
                      onClick={loadMoreExercises}
                      disabled={exercisesLoading}
                    >
                      {exercisesLoading ? 'Загрузка…' : 'Показать ещё'}
                    </button>
                  </div>
                ) : null}
              </>
            )}
          </section>
        )}
      </AppShell>

      <GeneratePlanDialog
        client={generateFor}
        onClose={() => setGenerateFor(null)}
        onSubmit={startGeneration}
      />
    </>
  )
}

function StatCard({
  icon,
  label,
  value,
  tone,
}: {
  icon: React.ReactNode
  label: string
  value: number
  tone: 'emerald' | 'sky' | 'violet'
}) {
  const tones = {
    emerald: 'bg-emerald-50 text-emerald-600',
    sky: 'bg-sky-50 text-sky-600',
    violet: 'bg-violet-50 text-violet-600',
  }
  return (
    <div className="card flex items-center gap-3 p-4">
      <span
        className={`grid h-10 w-10 place-items-center rounded-xl ${tones[tone]}`}
      >
        {icon}
      </span>
      <div>
        <p className="stat-label">{label}</p>
        <p className="stat-value">{value}</p>
      </div>
    </div>
  )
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

function GeneratePlanDialog({
  client,
  onClose,
  onSubmit,
}: {
  client: Client | null
  onClose: () => void
  onSubmit: (payload: {
    period: PlanPeriod
    focus?: string
    exercise_count?: number
    duration_minutes?: number
    weekly_sessions?: number
  }) => void
}) {
  const [period, setPeriod] = useState<PlanPeriod>('week')
  const [focus, setFocus] = useState('full_body')
  const [exerciseCount, setExerciseCount] = useState(5)
  const [duration, setDuration] = useState<number | undefined>(undefined)
  const [weeklySessions, setWeeklySessions] = useState<number | undefined>(
    client?.weekly_sessions ?? 3
  )
  const [loadedFor, setLoadedFor] = useState(client)

  // Диалог открывается для другого клиента — подставить его настройки.
  if (client !== loadedFor) {
    setLoadedFor(client)
    setPeriod('week')
    setWeeklySessions(client?.weekly_sessions ?? 3)
  }

  const submit = () => {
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
    <Modal
      open={client !== null}
      title="Сформировать программу"
      description={client ? `Клиент: ${client.full_name}` : undefined}
      onClose={onClose}
      footer={
        <>
          <button type="button" className="btn-secondary" onClick={onClose}>
            Отмена
          </button>
          <button type="button" className="btn-primary" onClick={submit}>
            <IconSparkles size={15} />
            Запустить ИИ
          </button>
        </>
      }
    >
      <div className="space-y-5">
        <div>
          <p className="label">Формат</p>
          <div className="grid grid-cols-3 gap-2">
            {(
              [
                { id: 'single', label: 'Тренировка', hint: '1 день' },
                { id: 'week', label: 'Неделя', hint: '3–4 недели скелета' },
                { id: 'month', label: 'Мезоцикл', hint: '4 недели прогрессии' },
              ] as { id: PlanPeriod; label: string; hint: string }[]
            ).map((option) => (
              <button
                key={option.id}
                type="button"
                onClick={() => setPeriod(option.id)}
                className={`rounded-xl border p-3 text-left transition ${
                  period === option.id
                    ? 'border-emerald-500 bg-emerald-50'
                    : 'border-slate-200 hover:border-slate-300'
                }`}
              >
                <span className="block text-sm font-semibold text-slate-900">
                  {option.label}
                </span>
                <span className="block text-[11px] text-slate-500">
                  {option.hint}
                </span>
              </button>
            ))}
          </div>
        </div>

        {period === 'single' ? (
          <>
            <div>
              <label className="label" htmlFor="focus">
                Фокус тренировки
              </label>
              <select
                id="focus"
                className="input"
                value={focus}
                onChange={(event) => setFocus(event.target.value)}
              >
                {FOCUS_OPTIONS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <p className="label">Упражнений: {exerciseCount}</p>
              <input
                type="range"
                min={3}
                max={10}
                value={exerciseCount}
                onChange={(event) =>
                  setExerciseCount(Number(event.target.value))
                }
                className="w-full accent-emerald-600"
              />
            </div>
            <div>
              <label className="label" htmlFor="duration">
                Длительность, мин (опционально)
              </label>
              <input
                id="duration"
                type="number"
                min={10}
                max={180}
                className="input"
                value={duration ?? ''}
                onChange={(event) =>
                  setDuration(
                    event.target.value ? Number(event.target.value) : undefined
                  )
                }
                placeholder="45"
              />
            </div>
          </>
        ) : (
          <div>
            <label className="label" htmlFor="sessions">
              Тренировок в неделю
            </label>
            <input
              id="sessions"
              type="number"
              min={1}
              max={7}
              className="input"
              value={weeklySessions ?? ''}
              onChange={(event) =>
                setWeeklySessions(
                  event.target.value ? Number(event.target.value) : undefined
                )
              }
              placeholder="3"
            />
            {period === 'month' ? (
              <p className="mt-2 flex items-center gap-1.5 text-xs text-slate-500">
                <IconPlus size={12} />
                Месячный план: калибровка → прогрессия → прогрессия →
                разгрузочная неделя.
              </p>
            ) : null}
          </div>
        )}
      </div>
    </Modal>
  )
}
