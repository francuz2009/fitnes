import { useCallback, useEffect, useMemo, useState } from 'react'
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
import { AppShell } from '../components/AppShell'
import { trainingGoalLabels } from '../api/clientProfile'
import { ToastStack } from '../components/Toast'
import { useToast } from '../components/useToast'
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Input,
  Modal,
  Select,
  Spinner,
  Tabs,
  Text,
} from '../components/ui'
import {
  IconCalendar,
  IconClipboard,
  IconDumbbell,
  IconPencil,
  IconPlus,
  IconSearch,
  IconSparkles,
  IconTrending,
  IconUsers,
} from '../components/icons'
import { levelLabel, muscleLabel } from '../lib/content'
import { groupPlansByMesocycle } from '../lib/plan'
import { MesocycleGroup } from '../components/MesocycleGroup'
import { TrainingInsights } from '../components/TrainingInsights'
import { TrainerTemplates } from '../components/TrainerTemplates'
import { TrainerQualitySummary } from '../components/TrainerQualitySummary'
import { PlanPreviewModal } from '../components/PlanPreviewModal'
import { deletePlan } from '../api/plans'

const EXERCISES_PAGE_SIZE = 60

const FOCUS_OPTIONS = [
  { value: 'full_body', label: 'Всё тело' },
  { value: 'legs', label: 'Ноги' },
  { value: 'chest', label: 'Грудь' },
  { value: 'back', label: 'Спина' },
  { value: 'shoulders', label: 'Плечи' },
  { value: 'arms', label: 'Руки' },
  { value: 'core', label: 'Пресс' },
]

export default function TrainerDashboard() {
  const navigate = useNavigate()
  const [user] = useState(() => getCurrentUser())
  const [toasts, toast] = useToast()

  const [tab, setTab] = useState<'clients' | 'exercises' | 'templates' | 'insights'>('clients')
  const [clients, setClients] = useState<Client[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [clientsLoadFailed, setClientsLoadFailed] = useState(false)
  const [search, setSearch] = useState('')

  const [expandedClient, setExpandedClient] = useState<number | null>(null)
  const [plans, setPlans] = useState<PlanSummary[]>([])
  const [plansLoading, setPlansLoading] = useState(false)
  const [summaryVersion, setSummaryVersion] = useState(0)
  const [planSummary, setPlanSummary] = useState<{
    clients: Client[]; version: number; pending: number | null; approvedClients: number | null
  } | null>(null)
  const [previewIds, setPreviewIds] = useState<number[] | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<PlanSummary | null>(null)
  const [deletingPlan, setDeletingPlan] = useState(false)
  const closePreview = useCallback(() => setPreviewIds(null), [])

  const [generateFor, setGenerateFor] = useState<Client | null>(null)
  const [generatingClientId, setGeneratingClientId] = useState<number | null>(null)

  const [exercises, setExercises] = useState<Exercise[]>([])
  const [exercisesLoading, setExercisesLoading] = useState(false)
  const [exercisesError, setExercisesError] = useState(false)
  const [exerciseQuery, setExerciseQuery] = useState('')
  const [hasMoreExercises, setHasMoreExercises] = useState(false)

  const handleLogout = async () => {
    // Сервер отзывает refresh-сессию; переход — после ответа.
    await logout()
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
      .catch(() => {
        if (!cancelled) {
          setClientsLoadFailed(true)
          toast.error('Не удалось загрузить клиентов')
        }
      })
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
        client.full_name.toLowerCase().includes(query) || client.email.toLowerCase().includes(query)
    )
  }, [clients, search])

  const visibleExercises = useMemo(() => {
    const query = exerciseQuery.trim().toLowerCase()
    if (!query) return exercises
    return exercises.filter(
      (exercise) =>
        exercise.name.toLowerCase().includes(query) ||
        exercise.primary_muscles.some((muscle) => muscle.toLowerCase().includes(query))
    )
  }, [exercises, exerciseQuery])

  useEffect(() => {
    if (isLoading || clientsLoadFailed) return
    let cancelled = false
    let next = 0
    let pending = 0
    let approvedClients = 0
    let failed = false
    const worker = async () => {
      while (!cancelled && next < clients.length) {
        const client = clients[next++]
        try {
          const clientPlans = await getPlansForClient(client.id)
          pending += clientPlans.filter((plan) => plan.status !== 'approved').length
          if (clientPlans.some((plan) => plan.status === 'approved')) approvedClients += 1
        } catch {
          failed = true
        }
      }
    }
    void Promise.all(Array.from({ length: Math.min(4, clients.length) }, worker)).then(() => {
      if (!cancelled) setPlanSummary({
        clients, version: summaryVersion,
        pending: failed ? null : pending, approvedClients: failed ? null : approvedClients,
      })
    })
    return () => { cancelled = true }
  }, [clients, clientsLoadFailed, isLoading, summaryVersion])

  const summary = planSummary?.clients === clients && planSummary.version === summaryVersion ? planSummary : null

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

  const removePlan = async () => {
    if (!deleteTarget || deletingPlan) return
    setDeletingPlan(true)
    try {
      await deletePlan(deleteTarget.id)
      setPlans((current) => current.filter((plan) => plan.id !== deleteTarget.id))
      setSummaryVersion((version) => version + 1)
      setDeleteTarget(null)
      toast.success('План удалён')
    } catch (error) {
      const detail = (error as { response?: { data?: { detail?: string } } }).response?.data?.detail
      toast.error(typeof detail === 'string' ? detail : 'Не удалось удалить план')
    } finally {
      setDeletingPlan(false)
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
      const { task_id } = await generatePlan({ client_id: client.id, ...payload })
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
            setSummaryVersion((version) => version + 1)
            const count = status.plan_ids?.length ?? 1
            toast.success(count > 1 ? `Готово: ${count} недели плана` : 'План успешно создан')
            const ids = status.plan_ids?.length ? status.plan_ids : status.plan_id ? [status.plan_id] : []
            if (ids.length) setPreviewIds(ids)
            setExpandedClient(client.id)
            setPlansLoading(true)
            try {
              setPlans(await getPlansForClient(client.id))
            } catch {
              toast.error('Не удалось обновить список планов')
            } finally {
              setPlansLoading(false)
            }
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
      const page = await getExercises({ limit: EXERCISES_PAGE_SIZE, offset: exercises.length })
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
          <Button
            variant="secondary"
            size="sm"
            className="hidden sm:inline-flex"
            leadingIcon={<IconDumbbell size={14} />}
            onClick={() => setTab('exercises')}
          >
            Библиотека
          </Button>
        }
      >
        <ToastStack messages={toasts} onDismiss={toast.dismiss} />
        {previewIds && (
          <PlanPreviewModal
            key={previewIds.join(',')}
            planIds={previewIds}
            onClose={closePreview}
            onEdit={(id) => {
              closePreview()
              navigate(`/dashboard/trainer/plans/${id}`)
            }}
          />
        )}
        {deleteTarget && (
          <Modal
            open
            title="Удалить план?"
            description={`План #${deleteTarget.id} будет удалён без возможности восстановления.`}
            onClose={() => { if (!deletingPlan) setDeleteTarget(null) }}
            footer={<>
              <Button variant="outline" disabled={deletingPlan} onClick={() => setDeleteTarget(null)}>Отмена</Button>
              <Button variant="danger" loading={deletingPlan} onClick={() => void removePlan()}>Удалить</Button>
            </>}
          />
        )}

        <div className="mb-6 grid gap-3 sm:grid-cols-3">
          <StatCard icon={<IconUsers size={18} />} label="Клиенты" value={clients.length} />
          <StatCard icon={<IconCalendar size={18} />} label="С утверждёнными планами" value={summary?.approvedClients ?? '—'} />
          <StatCard icon={<IconTrending size={18} />} label="Планы на проверку" value={summary?.pending ?? '—'} />
        </div>

        <details className="mb-4 rounded-xl border border-border bg-surface p-4">
          <summary className="cursor-pointer font-semibold">Оценки качества планов</summary>
          <div className="mt-3"><TrainerQualitySummary /></div>
        </details>

        <div className="mb-4 flex min-w-0 flex-col gap-3 lg:flex-row lg:items-center">
          <Tabs
            className="grid w-full grid-cols-2 gap-1 sm:inline-flex sm:w-auto [&>button]:min-h-11 [&>button]:justify-center [&>button]:px-2 sm:[&>button]:px-4"
            aria-label="Разделы кабинета"
            value={tab}
            onValueChange={(value) => setTab(value as 'clients' | 'exercises' | 'templates' | 'insights')}
            items={[
              { id: 'clients', label: 'Клиенты', icon: <IconUsers size={15} /> },
              { id: 'exercises', label: 'Библиотека', icon: <IconDumbbell size={15} /> },
              { id: 'templates', label: 'Шаблоны' },
              { id: 'insights', label: 'Прогресс' },
            ]}
          />
          {(tab === 'clients' || tab === 'exercises') && <div className="min-w-0 lg:ml-auto lg:w-72">
            <Input
              aria-label={tab === 'clients' ? 'Поиск клиента' : 'Поиск упражнения'}
              placeholder={tab === 'clients' ? 'Поиск клиента…' : 'Поиск упражнения…'}
              icon={<IconSearch size={16} />}
              value={tab === 'clients' ? search : exerciseQuery}
              onChange={(event) =>
                tab === 'clients' ? setSearch(event.target.value) : setExerciseQuery(event.target.value)
              }
            />
          </div>}
        </div>

        {tab === 'templates' && <TrainerTemplates clients={clients} onOpenPlan={(id) => navigate(`/dashboard/trainer/plans/${id}`)} />}
        {tab === 'insights' && <TrainerInsights clients={clients} />}
        {tab === 'clients' ? (
          isLoading ? (
            <Spinner label="Загружаем клиентов…" />
          ) : filteredClients.length === 0 ? (
            <EmptyState
              title="Клиентов пока нет"
              description="Когда клиент зарегистрируется и выберет вас тренером, он появится здесь."
            />
          ) : (
            <div className="grid items-start gap-4 [grid-template-columns:repeat(auto-fill,minmax(min(100%,21rem),1fr))]">
              {filteredClients.map((client) => (
                <Card key={client.id} className="w-full min-w-0 max-w-lg overflow-hidden">
                  <div className="flex items-start gap-3 p-4 sm:p-5">
                    <span className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-primary-soft text-sm font-bold text-primary">
                      {client.full_name
                        .split(' ')
                        .map((part) => part[0])
                        .join('')
                        .slice(0, 2)
                        .toUpperCase()}
                    </span>
                    <div className="min-w-0 flex-1">
                      <Text variant="body" className="truncate font-bold">
                        {client.full_name}
                      </Text>
                      <Text variant="caption" className="truncate">
                        {client.email}
                      </Text>
                      <div className="mt-2 flex flex-wrap gap-1.5">
                        <Badge tone="outline">
                          {client.fitness_level ? levelLabel(client.fitness_level) : 'Уровень не указан'}
                        </Badge>
                        <Badge tone="neutral">{client.weekly_sessions ?? '—'} трен./нед.</Badge>
                        {client.age ? <Badge tone="neutral">{client.age} лет</Badge> : null}
                        {client.training_goal ? <Badge tone="outline">{trainingGoalLabels[client.training_goal]}</Badge> : null}
                        {(client.extracted_limitations?.length ?? 0) > 0 ? (
                          <Badge tone="warning">{client.extracted_limitations?.length} огранич.</Badge>
                        ) : null}
                      </div>
                      {client.additional_sport ? (
                        <Text variant="caption" className="mt-2">Дополнительный спорт: {client.additional_sport}</Text>
                      ) : null}
                    </div>
                  </div>

                  <div className="grid grid-cols-[repeat(auto-fit,minmax(min(100%,9rem),1fr))] gap-2 border-t border-border/60 px-4 py-3 sm:px-5">
                    <Button
                      variant="outline"
                      size="sm"
                      className="min-h-11 w-full min-w-0"
                      leadingIcon={<IconClipboard size={14} />}
                      onClick={() => openPlans(client.id)}
                    >
                      Планы
                    </Button>
                    <Button
                      size="sm"
                      className="min-h-11 w-full min-w-0"
                      leadingIcon={<IconSparkles size={14} />}
                      loading={generatingClientId === client.id}
                      onClick={() => setGenerateFor(client)}
                    >
                      Сгенерировать
                    </Button>
                  </div>

                  {expandedClient === client.id ? (
                    <div className="animate-slide-up border-t border-border/60 bg-muted/40 px-5 py-4">
                      {plansLoading ? (
                        <Spinner label="Загружаем планы…" />
                      ) : plans.length === 0 ? (
                        <Text variant="body-sm">
                          Планов нет — нажмите «Сгенерировать», чтобы создать первый черновик.
                        </Text>
                      ) : (
                        <div className="space-y-2">
                          {groupPlansByMesocycle(plans).map((group, idx) => (
                            <MesocycleGroup
                              key={group.mesocycleId ?? `single-${idx}`}
                              weeks={group.weeks}
                              onOpen={(plan) => navigate(`/dashboard/trainer/plans/${plan.id}`)}
                              onDelete={setDeleteTarget}
                            />
                          ))}
                        </div>
                      )}
                    </div>
                  ) : null}
                </Card>
              ))}
            </div>
          )
        ) : tab === 'exercises' ? (
          <section className="space-y-4">
            {exercisesLoading && exercises.length === 0 ? (
              <Spinner label="Загружаем каталог…" />
            ) : exercisesError ? (
              <EmptyState
                title="Не удалось загрузить каталог"
                action={
                  <Button variant="outline" size="sm" onClick={() => setExercisesError(false)}>
                    Повторить
                  </Button>
                }
              />
            ) : visibleExercises.length === 0 ? (
              <EmptyState title="Ничего не найдено" description="Попробуйте другой запрос." />
            ) : (
              <>
                <div className="flex justify-end">
                  <Button
                    size="sm"
                    leadingIcon={<IconPlus size={14} />}
                    onClick={() => navigate('/dashboard/trainer/exercises/new')}
                  >
                    Новое упражнение
                  </Button>
                </div>
                <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                  {visibleExercises.map((exercise) => (
                    <Card key={exercise.id} interactive className="group flex flex-col p-4">
                      <Text variant="body" className="font-semibold group-hover:text-primary">
                        {exercise.name}
                      </Text>
                      <div className="mt-2 flex flex-wrap gap-1.5">
                        {exercise.primary_muscles.slice(0, 3).map((muscle) => (
                          <Badge key={muscle} tone="primary">
                            {muscleLabel(muscle)}
                          </Badge>
                        ))}
                        {exercise.difficulty_level ? (
                          <Badge tone="neutral">{levelLabel(exercise.difficulty_level)}</Badge>
                        ) : null}
                      </div>
                      {exercise.equipment.length > 0 ? (
                        <Text variant="caption" className="mt-2">
                          {exercise.equipment.join(' · ')}
                        </Text>
                      ) : null}
                      <Button
                        variant="outline"
                        size="sm"
                        className="mt-3 self-start"
                        leadingIcon={<IconPencil size={13} />}
                        onClick={() => navigate(`/dashboard/trainer/exercises/${exercise.id}`)}
                      >
                        Открыть
                      </Button>
                    </Card>
                  ))}
                </div>
                {hasMoreExercises && !exerciseQuery ? (
                  <div className="text-center">
                    <Button variant="outline" onClick={loadMoreExercises} loading={exercisesLoading}>
                      Показать ещё
                    </Button>
                  </div>
                ) : null}
              </>
            )}
          </section>
        ) : null}
      </AppShell>

      <GeneratePlanDialog client={generateFor} onClose={() => setGenerateFor(null)} onSubmit={startGeneration} />
    </>
  )
}

function StatCard({ icon, label, value }: { icon: React.ReactNode; label: string; value: number | string }) {
  return (
    <Card className="flex min-w-0 items-center gap-3 p-3 sm:p-4">
      <span className="grid h-10 w-10 place-items-center rounded-lg bg-primary-soft text-primary">{icon}</span>
      <div className="min-w-0">
        <Text variant="caption" className="uppercase tracking-wide">
          {label}
        </Text>
        <Text as="p" variant="display-sm" className="tabular-nums">
          {value}
        </Text>
      </div>
    </Card>
  )
}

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
  const [weeklySessions, setWeeklySessions] = useState<number | undefined>(client?.weekly_sessions ?? 3)
  const [loadedFor, setLoadedFor] = useState(client)

  if (client !== loadedFor) {
    setLoadedFor(client)
    setPeriod('week')
    setWeeklySessions(client?.weekly_sessions ?? 3)
  }

  const submit = () => {
    if (period === 'single') {
      onSubmit({ period, focus, exercise_count: exerciseCount, duration_minutes: duration })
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
          <Button variant="outline" onClick={onClose}>
            Отмена
          </Button>
          <Button leadingIcon={<IconSparkles size={15} />} onClick={submit}>
            Запустить ИИ
          </Button>
        </>
      }
    >
      <div className="space-y-5">
        <div>
          <Text variant="caption" className="mb-2 block uppercase tracking-wide">
            Формат
          </Text>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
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
                aria-pressed={period === option.id}
                className={`rounded-lg border p-3 text-left transition ${
                  period === option.id
                    ? 'border-primary bg-primary-soft'
                    : 'border-border hover:border-primary/40'
                }`}
              >
                <Text as="span" variant="body" className="block font-semibold">
                  {option.label}
                </Text>
                <Text as="span" variant="caption" className="block">
                  {option.hint}
                </Text>
              </button>
            ))}
          </div>
        </div>

        {period === 'single' ? (
          <>
            <Select label="Фокус тренировки" value={focus} onChange={(event) => setFocus(event.target.value)}>
              {FOCUS_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </Select>
            <div>
              <Text variant="caption" className="mb-1.5 block">
                Упражнений: {exerciseCount}
              </Text>
              <input
                type="range"
                min={3}
                max={10}
                value={exerciseCount}
                onChange={(event) => setExerciseCount(Number(event.target.value))}
                className="w-full accent-primary"
                aria-label="Количество упражнений"
              />
            </div>
            <Input
              label="Длительность, мин (опционально)"
              type="number"
              min={10}
              max={180}
              value={duration ?? ''}
              onChange={(event) =>
                setDuration(event.target.value ? Number(event.target.value) : undefined)
              }
              placeholder="45"
            />
          </>
        ) : (
          <div>
            <Input
              label="Тренировок в неделю"
              type="number"
              min={1}
              max={7}
              value={weeklySessions ?? ''}
              onChange={(event) =>
                setWeeklySessions(event.target.value ? Number(event.target.value) : undefined)
              }
              placeholder="3"
            />
            {period === 'month' ? (
              <Text variant="caption" className="mt-2 flex items-center gap-1.5">
                <IconCalendar size={12} />
                Месячный план: калибровка → прогрессия → прогрессия → разгрузочная неделя.
              </Text>
            ) : null}
          </div>
        )}
      </div>
    </Modal>
  )
}

function TrainerInsights({ clients }: { clients: Client[] }) {
  const [clientId, setClientId] = useState('')
  return (
    <div className="space-y-4">
      <label className="flex flex-col gap-1 text-sm">Клиент
        <Select aria-label="Клиент" value={clientId} onChange={(event) => setClientId(event.target.value)}>
          <option value="">Выберите клиента</option>
          {clients.map((client) => <option key={client.id} value={client.id}>{client.full_name}</option>)}
        </Select>
      </label>
      {clientId && <TrainingInsights clientId={Number(clientId)} />}
    </div>
  )
}
