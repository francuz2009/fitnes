import { useEffect, useMemo, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import {
  addExercise,
  approvePlan,
  deleteExercise,
  getCurrentUser,
  getExercises,
  getPlanVersions,
  logout,
  regenerateDay,
  replaceExercise,
  revertPlanToVersion,
  updateExercise,
} from '../api'
import type { Exercise, PlanComment, PlanVersionSummary, TrainingDay } from '../api'
import { AppShell } from '../components/AppShell'
import { ToastStack } from '../components/Toast'
import { useToast } from '../components/useToast'
import {
  Alert,
  Badge,
  Button,
  Card,
  Input,
  Modal,
  Spinner,
  Tabs,
  Text,
} from '../components/ui'
import {
  IconAlert,
  IconArrowLeft,
  IconCheck,
  IconChevronDown,
  IconClipboard,
  IconEdit,
  IconHistory,
  IconSearch,
  IconSend,
  IconShield,
  IconSparkles,
  IconTrash,
  IconTrending,
} from '../components/icons'
import {
  WEEKDAYS,
  WEEKDAYS_FULL,
  focusAccent,
  formatDate,
  formatDateTime,
  parseRir,
  parseTempo,
  planVolume,
  statusMeta,
  totalSets,
} from '../lib/plan'
import { levelLabel, muscleLabel } from '../lib/content'
import { usePlan } from '../lib/usePlan'
import { RegenerateDayModal } from '../components/RegenerateDayModal'
import { SharePlanModal } from '../components/SharePlanModal'
import { PlanReviews } from '../components/PlanReviews'
import { SavePlanTemplate } from '../components/SavePlanTemplate'

export default function PlanEditor() {
  const { planId } = useParams<{ planId: string }>()
  const navigate = useNavigate()
  const [toasts, toast] = useToast()
  const [user] = useState(() => getCurrentUser())
  const numericId = planId ? Number(planId) : null

  const { bundle, isLoading, error, reload, setPlan, setVersions } = usePlan(numericId)
  const [busy, setBusy] = useState(false)
  const [showApprove, setShowApprove] = useState(false)
  const [picker, setPicker] = useState<{ dayIndex: number; exIndex: number | null } | null>(null)
  const [editing, setEditing] = useState<{ dayIndex: number; exIndex: number } | null>(null)
  const [sidebarTab, setSidebarTab] = useState<'history' | 'comments'>('history')
  const [regenerateDayIndex, setRegenerateDayIndex] = useState<number | null>(null)
  const [isRegenerating, setIsRegenerating] = useState(false)
  const [showShare, setShowShare] = useState(false)

  const plan = bundle?.plan ?? null
  const versions = bundle?.versions ?? []
  const comments = bundle?.comments ?? []

  useEffect(() => {
    if (!user) navigate('/', { replace: true })
  }, [user, navigate])

  const trainingDays = useMemo(
    () =>
      (plan?.plan_data.days ?? [])
        .map((day, index) => ({ ...day, index }))
        .filter((day) => day.exercises.length > 0)
        .sort((a, b) => a.day_of_week - b.day_of_week),
    [plan]
  )

  const usedIds = useMemo(
    () =>
      new Set(
        (plan?.plan_data.days ?? []).flatMap((day) =>
          day.exercises.map((ex) => ex.exercise_variant_id)
        )
      ),
    [plan]
  )

  const isEditable = plan !== null && plan.status !== 'approved'
  const warnings = plan?.plan_data.warnings ?? []
  const volume = planVolume(plan)
  const status = plan ? statusMeta(plan.status) : null

  const handleLogout = async () => {
    // Сервер отзывает refresh-сессию; переход — после ответа.
    await logout()
    navigate('/', { replace: true })
  }

  const refreshVersions = async () => {
    if (numericId === null) return
    setVersions(await getPlanVersions(numericId).catch(() => []))
  }

  const saveExercise = async (
    dayIndex: number,
    exIndex: number,
    patch: { sets?: number; reps?: string; rest_sec?: number; weight_kg?: number | null }
  ) => {
    if (!plan || numericId === null) return
    setBusy(true)
    try {
      const planData = await updateExercise(numericId, dayIndex, exIndex, patch)
      setPlan({ ...plan, plan_data: planData, status: 'edited' })
      await refreshVersions()
      toast.success('Упражнение обновлено')
      setEditing(null)
    } catch {
      toast.error('Не удалось обновить упражнение')
    } finally {
      setBusy(false)
    }
  }

  const removeExercise = async (dayIndex: number, exIndex: number) => {
    if (!plan || numericId === null) return
    setBusy(true)
    try {
      const planData = await deleteExercise(numericId, dayIndex, exIndex)
      setPlan({ ...plan, plan_data: planData, status: 'edited' })
      await refreshVersions()
      toast.success('Упражнение удалено')
    } catch {
      toast.error('Не удалось удалить упражнение')
    } finally {
      setBusy(false)
    }
  }

  const pickExercise = async (variantId: number) => {
    if (!plan || numericId === null || !picker) return
    setBusy(true)
    try {
      const planData =
        picker.exIndex === null
          ? await addExercise(numericId, picker.dayIndex, {
              exercise_variant_id: variantId,
              sets: 3,
              reps: '8-12',
            })
          : await replaceExercise(numericId, picker.dayIndex, picker.exIndex, {
              new_variant_id: variantId,
              reason: 'Заменено тренером',
            })
      setPlan({ ...plan, plan_data: planData, status: 'edited' })
      await refreshVersions()
      toast.success(picker.exIndex === null ? 'Упражнение добавлено' : 'Упражнение заменено')
      setPicker(null)
    } catch {
      toast.error('Не удалось изменить план')
    } finally {
      setBusy(false)
    }
  }

  const approve = async () => {
    if (numericId === null) return
    setBusy(true)
    try {
      const result = await approvePlan(numericId)
      toast.success('План утверждён — клиент видит его в кабинете')
      const pct = (result.diff_stats as { change_percentage?: number } | null)?.change_percentage
      if (typeof pct === 'number') toast.info(`Правок тренера: ${pct.toFixed(1)}%`)
      setShowApprove(false)
      await reload()
      setShowShare(true)
    } catch {
      toast.error('Не удалось утвердить план')
    } finally {
      setBusy(false)
    }
  }

  const revert = async (version: PlanVersionSummary) => {
    if (numericId === null) return
    try {
      await revertPlanToVersion(numericId, version.id)
      toast.success(`Откат к v${version.version_number}`)
      await reload()
    } catch {
      toast.error('Не удалось выполнить откат')
    }
  }

  const handleRegenerateDay = async (feedback: string) => {
    if (!plan || numericId === null || regenerateDayIndex === null) return
    setIsRegenerating(true)
    try {
      const newPlanData = await regenerateDay(
        numericId,
        regenerateDayIndex,
        feedback.trim() || null
      )
      setPlan({ ...plan, plan_data: newPlanData, status: 'edited' })
      await refreshVersions()
      toast.success('День перегенерирован')
      setRegenerateDayIndex(null)
    } catch (e: unknown) {
      const err = e as { response?: { data?: { detail?: string } } }
      toast.error(err.response?.data?.detail ?? 'Не удалось перегенерировать день')
    } finally {
      setIsRegenerating(false)
    }
  }

  const activeExercise =
    editing && plan
      ? (plan.plan_data.days[editing.dayIndex]?.exercises[editing.exIndex] ?? null)
      : null

  return (
    <>
      <AppShell
        title={plan ? `План от ${formatDate(plan.week_start_date)}` : 'План'}
        subtitle={plan ? `${status?.label} · ${plan.ai_model_version} · #${plan.id}` : undefined}
        role="trainer"
        userName={user?.full_name ?? ''}
        onLogout={handleLogout}
        actions={
          <Button
            variant="outline"
            size="sm"
            leadingIcon={<IconArrowLeft size={14} />}
            onClick={() => navigate('/dashboard/trainer')}
          >
            К клиентам
          </Button>
        }
      >
        <ToastStack messages={toasts} onDismiss={toast.dismiss} />

        {error ? (
          <div className="space-y-3">
            <Alert tone="error" title="Ошибка загрузки плана">
              {error}
            </Alert>
            <Button variant="outline" onClick={() => navigate('/dashboard/trainer')}>
              Вернуться к клиентам
            </Button>
          </div>
        ) : isLoading || !plan ? (
          <Spinner label="Загружаем план…" />
        ) : (
          <>
            <div className="sticky top-16 z-20 mb-4 flex flex-wrap items-center gap-2 rounded-xl border border-border bg-surface p-3 shadow-sm sm:top-20">
              <span className="mr-auto text-sm font-semibold text-foreground">{status?.label}</span>
              <Button href="#plan-checks" variant="outline" className="min-h-11">Проверки</Button>
              <Button href="#plan-template" variant="outline" className="min-h-11">Шаблон</Button>
              {isEditable && (
                <Button className="min-h-11" leadingIcon={<IconCheck size={16} />}
                  onClick={() => setShowApprove(true)} disabled={busy}>
                  Утвердить план
                </Button>
              )}
            </div>
          <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
            <div className="space-y-4">
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                <Metric label="Тренировок" value={volume.trainingDays} />
                <Metric label="Упражнений" value={volume.exercises} />
                <Metric label="Сетов" value={volume.sets} />
                <Metric label="Длительность" value={volume.minutes} suffix="мин" />
              </div>

              <div id="plan-checks" className="scroll-mt-48">
              {warnings.length > 0 ? (
                <Alert tone="warning" title={`Правила нашли ${warnings.length} замечаний`}>
                  <ul className="space-y-1">
                    {warnings.map((warning) => (
                      <li key={warning} className="flex gap-2">
                        <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-warning" />
                        <span>{warning}</span>
                      </li>
                    ))}
                  </ul>
                </Alert>
              ) : (
                <Alert tone="success" title="Правила пройдены">
                  Скелет сплита покрыт, объём на группы в норме.
                </Alert>
              )}

              </div>

              {trainingDays.map((day) => (
                <DayCard
                  key={day.index}
                  day={day}
                  editable={isEditable && !busy}
                  onAdd={() => setPicker({ dayIndex: day.index, exIndex: null })}
                  onEdit={(exIndex) => setEditing({ dayIndex: day.index, exIndex })}
                  onReplace={(exIndex) => setPicker({ dayIndex: day.index, exIndex })}
                  onDelete={(exIndex) => removeExercise(day.index, exIndex)}
                  onRegenerate={() => setRegenerateDayIndex(day.index)}
                />
              ))}

              {!isEditable && (
                <div className="space-y-3">
                  <Alert tone="info" title="План утверждён">
                    Клиент видит эту версию. Для изменений создайте новый план.
                  </Alert>
                  <Button block variant="outline" size="lg" leadingIcon={<IconSend size={16} />}
                    onClick={() => setShowShare(true)}>
                    Поделиться списком упражнений
                  </Button>
                </div>
              )}
            </div>

            <aside className="space-y-4 lg:sticky lg:top-24 lg:self-start">
              {plan?.plan_data.quality_report && (
                <Card className="space-y-2 p-4">
                  <h2 className="font-semibold">Проверки при генерации</h2>
                  <p className="text-sm text-muted-foreground">
                    {plan.plan_data.quality_report.training_days} тренировок · {plan.plan_data.quality_report.exercise_count} упражнений
                  </p>
                  <ul className="space-y-2 text-sm">
                    {plan.plan_data.quality_report.checks.map((check) => (
                      <li key={check.code}>
                        <span className={check.passed ? 'text-success' : 'text-danger'}>{check.passed ? 'Пройдено' : 'Требует внимания'}</span>
                        {' · '}{check.detail}
                      </li>
                    ))}
                  </ul>
                </Card>
              )}
              {plan && <PlanReviews planId={plan.id} />}
              <div id="plan-template" className="scroll-mt-48">
                <SavePlanTemplate key={plan.id} planId={plan.id} canSaveMesocycle={Boolean(plan.mesocycle_id)} />
              </div>

              <Card className="p-4">
                <div className="mb-3">
                  <Tabs
                    aria-label="История и комментарии"
                    value={sidebarTab}
                    onValueChange={(value) => setSidebarTab(value as 'history' | 'comments')}
                    items={[
                      { id: 'history', label: 'История', icon: <IconHistory size={13} /> },
                      { id: 'comments', label: 'Комментарии', icon: <IconClipboard size={13} /> },
                    ]}
                  />
                </div>

                {sidebarTab === 'history' ? (
                  versions.length === 0 ? (
                    <Text variant="body-sm">Версий пока нет.</Text>
                  ) : (
                    <ol className="relative space-y-3 border-l border-border pl-4">
                      {versions.map((version) => (
                        <li key={version.id} className="relative">
                          <span className="absolute -left-[21px] top-1.5 h-2.5 w-2.5 rounded-full border-2 border-surface bg-primary" />
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <Text variant="body" className="font-semibold">
                              v{version.version_number}
                            </Text>
                            <Text variant="caption" className="uppercase tracking-wide">
                              {version.change_source}
                            </Text>
                          </div>
                          <Text variant="caption">{formatDateTime(version.created_at)}</Text>
                          {version.changed_by_name ? (
                            <Text variant="caption">{version.changed_by_name}</Text>
                          ) : null}
                          {isEditable ? (
                            <button
                              type="button"
                              onClick={() => revert(version)}
                              className="mt-1 text-xs font-semibold text-primary hover:underline"
                            >
                              Откатить к v{version.version_number}
                            </button>
                          ) : null}
                        </li>
                      ))}
                    </ol>
                  )
                ) : comments.length === 0 ? (
                  <Text variant="body-sm">Комментариев после утверждения ещё нет.</Text>
                ) : (
                  <ul className="space-y-3">
                    {comments.map((comment: PlanComment) => (
                      <li key={comment.id} className="rounded-lg bg-muted/60 p-3">
                        <Text variant="caption" className="font-semibold text-foreground">
                          {comment.author_name} · {formatDateTime(comment.created_at)}
                        </Text>
                        <Text variant="body" className="mt-1">
                          {comment.comment_text}
                        </Text>
                      </li>
                    ))}
                  </ul>
                )}
              </Card>

              <Card variant="muted" className="p-4">
                <Text variant="caption" className="mb-1 flex items-center gap-1.5 font-semibold text-foreground">
                  <IconShield size={14} />
                  Ответственность тренера
                </Text>
                <Text variant="caption">
                  После утверждения клиент видит план в личном кабинете. ИИ готовит черновик — финальное
                  решение и безопасность за вами.
                </Text>
              </Card>
            </aside>
          </div>
          </>
        )}
      </AppShell>

      <ExercisePicker
        open={picker !== null}
        replacing={picker?.exIndex !== null && picker?.exIndex !== undefined}
        usedIds={usedIds}
        onClose={() => setPicker(null)}
        onPick={(exercise) => pickExercise(exercise.id)}
      />

      <EditExerciseModal
        open={editing !== null}
        exercise={activeExercise}
        onClose={() => setEditing(null)}
        onSave={(patch) => {
          if (editing) saveExercise(editing.dayIndex, editing.exIndex, patch)
        }}
      />

      <RegenerateDayModal
        open={regenerateDayIndex !== null}
        day={
          regenerateDayIndex !== null && plan ? plan.plan_data.days[regenerateDayIndex] : null
        }
        isLoading={isRegenerating}
        onCancel={() => setRegenerateDayIndex(null)}
        onSubmit={handleRegenerateDay}
      />

      <SharePlanModal
        open={showShare}
        plan={plan}
        onClose={() => setShowShare(false)}
        onNotify={(message, tone) => (tone === 'success' ? toast.success(message) : toast.error(message))}
      />

      <Modal
        open={showApprove}
        title="Утвердить план?"
        description="После утверждения план станет доступен клиенту, а веса упражнений обновятся."
        onClose={() => setShowApprove(false)}
        footer={
          <>
            <Button variant="outline" onClick={() => setShowApprove(false)}>
              Отмена
            </Button>
            <Button onClick={approve} loading={busy}>
              Утвердить
            </Button>
          </>
        }
      >
        {warnings.length > 0 ? (
          <Alert tone="warning" title={`Замечаний: ${warnings.length}`}>
            <ul className="list-disc space-y-1 pl-4">
              {warnings.slice(0, 5).map((warning) => (
                <li key={warning}>{warning}</li>
              ))}
            </ul>
          </Alert>
        ) : (
          <Alert tone="success">Предупреждений нет — план готов к утверждению.</Alert>
        )}
      </Modal>
    </>
  )
}

function Metric({ label, value, suffix }: { label: string; value: number; suffix?: string }) {
  return (
    <Card className="px-4 py-3">
      <Text variant="caption" className="uppercase tracking-wide">
        {label}
      </Text>
      <Text as="p" variant="display-sm" className="tabular-nums">
        {value}
        {suffix ? <span className="ml-1 text-sm font-semibold text-muted-foreground">{suffix}</span> : null}
      </Text>
    </Card>
  )
}

function DayCard({
  day,
  editable,
  onAdd,
  onEdit,
  onReplace,
  onDelete,
  onRegenerate,
}: {
  day: TrainingDay & { index: number }
  editable: boolean
  onAdd: () => void
  onEdit: (index: number) => void
  onReplace: (index: number) => void
  onDelete: (index: number) => void
  onRegenerate: () => void
}) {
  const [open, setOpen] = useState(true)
  const accent = focusAccent[day.focus] ?? 'from-slate-500 to-slate-700'

  return (
    <Card className="overflow-hidden">
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        aria-expanded={open}
        className="flex w-full min-w-0 items-center gap-3 px-3 py-4 text-left transition hover:bg-muted/40 sm:px-5"
      >
        <span
          className={`grid h-10 w-10 shrink-0 place-items-center rounded-lg bg-gradient-to-br ${accent} text-sm font-bold text-white`}
        >
          {WEEKDAYS[day.day_of_week - 1]}
        </span>
        <span className="min-w-0 flex-1">
          <Text variant="body" className="block font-bold">
            {WEEKDAYS_FULL[day.day_of_week - 1]} · {day.focus}
          </Text>
          <Text variant="caption" className="block">
            {day.exercises.length} упражнений · {totalSets(day.exercises)} сетов
          </Text>
        </span>
        <IconChevronDown
          size={18}
          className={`shrink-0 text-muted-foreground transition ${open ? 'rotate-180' : ''}`}
        />
      </button>

      {open ? (
        <>
          {editable ? (
            <div className="flex justify-end border-t border-border/60 bg-muted/30 px-3 py-2 sm:px-5">
              <Button
                variant="ghost"
                size="sm"
                leadingIcon={<IconSparkles size={13} />}
                onClick={onRegenerate}
                title="Перегенерировать весь день через ИИ — можно с фидбеком"
              >
                Перегенерировать день
              </Button>
            </div>
          ) : null}

          <div className="divide-y divide-border/60 border-t border-border/60">
            {day.exercises.map((exercise, index) => {
              const rir = parseRir(exercise.intensity_note)
              const tempo = parseTempo(exercise.intensity_note)
              return (
                <div key={`${exercise.exercise_variant_id}-${index}`} className="grid grid-cols-[auto_minmax(0,1fr)] items-start gap-x-3 gap-y-2 px-3 py-3 sm:flex sm:gap-3 sm:px-5">
                  <span className="mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-md bg-muted text-xs font-bold text-muted-foreground">
                    {index + 1}
                  </span>
                  <div className="min-w-0 flex-1">
                    <Text variant="body" className="font-semibold">
                      {exercise.exercise_name}
                    </Text>
                    <div className="mt-1 flex flex-wrap gap-1.5">
                      <Badge tone="outline">
                        {exercise.sets} × {exercise.reps}
                      </Badge>
                      {rir !== null ? <Badge tone="neutral">RIR {rir}</Badge> : null}
                      {tempo ? <Badge tone="neutral">темп {tempo}</Badge> : null}
                      <Badge tone="neutral">{exercise.rest_sec} с отдых</Badge>
                      {exercise.weight_kg ? <Badge tone="primary">{exercise.weight_kg} кг</Badge> : null}
                    </div>
                    {exercise.rationale ? (
                      <Text variant="body-sm" className="mt-1.5">
                        {exercise.rationale}
                      </Text>
                    ) : null}
                  </div>
                  {editable ? (
                    <div className="col-start-2 flex shrink-0 flex-wrap gap-1 sm:ml-auto">
                      <IconButton label="Изменить" onClick={() => onEdit(index)}>
                        <IconEdit size={15} />
                      </IconButton>
                      <IconButton label="Заменить" onClick={() => onReplace(index)}>
                        <IconTrending size={15} />
                      </IconButton>
                      <IconButton label="Удалить" onClick={() => onDelete(index)} danger>
                        <IconTrash size={15} />
                      </IconButton>
                    </div>
                  ) : null}
                </div>
              )
            })}
            {editable ? (
              <div className="px-3 py-3 sm:px-5">
                <Button variant="outline" size="sm" block onClick={onAdd}>
                  Добавить упражнение
                </Button>
              </div>
            ) : null}
          </div>
        </>
      ) : null}
    </Card>
  )
}

function IconButton({
  label,
  onClick,
  danger,
  children,
}: {
  label: string
  onClick: () => void
  danger?: boolean
  children: React.ReactNode
}) {
  return (
    <button
      type="button"
      title={label}
      aria-label={label}
      onClick={onClick}
      className={`grid h-10 w-10 place-items-center rounded-md transition ${
        danger
          ? 'text-muted-foreground hover:bg-danger-soft hover:text-danger'
          : 'text-muted-foreground hover:bg-muted hover:text-foreground'
      }`}
    >
      {children}
    </button>
  )
}

function ExercisePicker({
  open,
  replacing,
  usedIds,
  onClose,
  onPick,
}: {
  open: boolean
  replacing: boolean
  usedIds?: Set<number>
  onClose: () => void
  onPick: (exercise: Exercise) => void
}) {
  const [query, setQuery] = useState('')
  const [list, setList] = useState<Exercise[]>([])
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    if (!open) return
    let cancelled = false
    const timer = window.setTimeout(() => {
      if (cancelled) return
      setLoading(true)
      getExercises({ q: query || undefined, limit: 30 })
        .then((page) => {
          if (!cancelled) setList(page)
        })
        .finally(() => {
          if (!cancelled) setLoading(false)
        })
    }, 250)
    return () => {
      cancelled = true
      window.clearTimeout(timer)
    }
  }, [open, query])

  return (
    <Modal
      open={open}
      title={replacing ? 'Заменить упражнение' : 'Добавить упражнение'}
      description="Поиск по каталогу — название или группа мышц."
      onClose={onClose}
    >
      <div className="mb-3">
        <Input
          autoFocus
          aria-label="Поиск упражнения"
          placeholder="Например: приседания или грудь"
          icon={<IconSearch size={16} />}
          value={query}
          onChange={(event) => setQuery(event.target.value)}
        />
      </div>
      <div className="max-h-80 space-y-1.5 overflow-y-auto pr-1">
        {loading ? (
          <Spinner label="Ищем…" />
        ) : list.length === 0 ? (
          <Text variant="body-sm" className="py-6 text-center">
            Ничего не найдено
          </Text>
        ) : (
          list.map((exercise) => {
            const isUsed = !replacing && usedIds?.has(exercise.id)
            return (
              <button
                key={exercise.id}
                type="button"
                onClick={() => !isUsed && onPick(exercise)}
                disabled={Boolean(isUsed)}
                className={`flex w-full items-center gap-3 rounded-lg border px-3 py-2.5 text-left transition ${
                  isUsed
                    ? 'cursor-not-allowed border-border/60 bg-muted/50 opacity-60'
                    : 'border-border hover:border-primary/40 hover:bg-primary-soft/50'
                }`}
              >
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-sm font-semibold text-foreground">
                    {exercise.name}
                    {isUsed ? (
                      <span className="ml-2 text-[11px] font-medium text-muted-foreground">уже в плане</span>
                    ) : null}
                  </span>
                  <span className="block truncate text-xs text-muted-foreground">
                    {exercise.primary_muscles.map(muscleLabel).join(' · ') || 'без группы'} ·{' '}
                    {levelLabel(exercise.difficulty_level)}
                  </span>
                </span>
                <Text as="span" variant="caption">
                  #{exercise.id}
                </Text>
              </button>
            )
          })
        )}
      </div>
    </Modal>
  )
}

function EditExerciseModal({
  open,
  exercise,
  onClose,
  onSave,
}: {
  open: boolean
  exercise: {
    sets: number | null
    reps: string | null
    rest_sec?: number | null
    weight_kg?: number | null
  } | null
  onClose: () => void
  onSave: (patch: { sets?: number; reps?: string; rest_sec?: number; weight_kg?: number | null }) => void
}) {
  const [sets, setSets] = useState<number>(exercise?.sets ?? 3)
  const [reps, setReps] = useState(exercise?.reps ?? '8-12')
  const [rest, setRest] = useState<number>(exercise?.rest_sec ?? 120)
  const [weight, setWeight] = useState(exercise?.weight_kg ? String(exercise.weight_kg) : '')
  const [loadedFor, setLoadedFor] = useState(exercise)

  if (exercise !== loadedFor) {
    setLoadedFor(exercise)
    setSets(exercise?.sets ?? 3)
    setReps(exercise?.reps ?? '8-12')
    setRest(exercise?.rest_sec ?? 120)
    setWeight(exercise?.weight_kg ? String(exercise.weight_kg) : '')
  }

  return (
    <Modal
      open={open}
      title="Параметры упражнения"
      onClose={onClose}
      footer={
        <>
          <Button variant="outline" onClick={onClose}>
            Отмена
          </Button>
          <Button
            onClick={() => onSave({ sets, reps, rest_sec: rest, weight_kg: weight ? Number(weight) : null })}
          >
            Сохранить
          </Button>
        </>
      }
    >
      <div className="grid grid-cols-2 gap-3">
        <Input
          label="Подходы"
          type="number"
          min={1}
          max={20}
          value={sets}
          onChange={(event) => setSets(Number(event.target.value))}
        />
        <Input label="Повторения" value={reps} onChange={(event) => setReps(event.target.value)} />
        <Input
          label="Отдых, с"
          type="number"
          min={0}
          max={600}
          step={15}
          value={rest}
          onChange={(event) => setRest(Number(event.target.value))}
        />
        <Input
          label="Вес, кг"
          type="number"
          min={0}
          step={0.5}
          value={weight}
          onChange={(event) => setWeight(event.target.value)}
          placeholder="—"
        />
      </div>
    </Modal>
  )
}

export { IconAlert }
