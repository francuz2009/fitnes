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
import type {
  Exercise,
  PlanComment,
  PlanVersionSummary,
  TrainingDay,
} from '../api'
import { AppShell, Modal, Spinner } from '../components/AppShell'
import { InlineAlert, ToastStack } from '../components/Toast'
import { useToast } from '../components/useToast'
import {
  IconAlert,
  IconCheck,
  IconChevronDown,
  IconClipboard,
  IconEdit,
  IconHistory,
  IconPencil,
  IconSearch,
  IconShield,
  IconSparkles, // ← NEW: для кнопки «Перегенерировать день»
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
import { usePlan } from '../lib/usePlan'
import { RegenerateDayModal } from '../components/RegenerateDayModal'

const LEVEL_OPTIONS: Record<string, string> = {
  beginner: 'Новичок',
  intermediate: 'Средний',
  advanced: 'Продвинутый',
}

export default function PlanEditor() {
  const { planId } = useParams<{ planId: string }>()
  const navigate = useNavigate()
  const [toasts, toast] = useToast()
  const [user] = useState(() => getCurrentUser())
  const numericId = planId ? Number(planId) : null

  const { bundle, isLoading, error, reload, setPlan, setVersions } =
    usePlan(numericId)
  const [busy, setBusy] = useState(false)
  const [showApprove, setShowApprove] = useState(false)
  const [picker, setPicker] = useState<{
    dayIndex: number
    exIndex: number | null
  } | null>(null)
  const [editing, setEditing] = useState<{
    dayIndex: number
    exIndex: number
  } | null>(null)
  const [sidebarTab, setSidebarTab] = useState<'history' | 'comments'>(
    'history'
  )
  const [regenerateDayIndex, setRegenerateDayIndex] = useState<number | null>(
    null
  )
  const [isRegenerating, setIsRegenerating] = useState(false)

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

  // ID всех упражнений, уже добавленных в план (для disabled в ExercisePicker)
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

  const handleLogout = () => {
    logout()
    navigate('/', { replace: true })
  }

  const refreshVersions = async () => {
    if (numericId === null) return
    setVersions(await getPlanVersions(numericId).catch(() => []))
  }

  const saveExercise = async (
    dayIndex: number,
    exIndex: number,
    patch: {
      sets?: number
      reps?: string
      rest_sec?: number
      weight_kg?: number | null
    }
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
    if (!window.confirm('Удалить упражнение из плана?')) return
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
      toast.success(
        picker.exIndex === null ? 'Упражнение добавлено' : 'Упражнение заменено'
      )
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
      const pct = (result.diff_stats as { change_percentage?: number } | null)
        ?.change_percentage
      if (typeof pct === 'number') {
        toast.info(`Правок тренера: ${pct.toFixed(1)}%`)
      }
      setShowApprove(false)
      await reload()
    } catch {
      toast.error('Не удалось утвердить план')
    } finally {
      setBusy(false)
    }
  }

  const revert = async (version: PlanVersionSummary) => {
    if (numericId === null) return
    if (
      !window.confirm(
        `Откатить к версии v${version.version_number}? Текущая версия сохранится.`
      )
    ) {
      return
    }
    try {
      await revertPlanToVersion(numericId, version.id)
      toast.success(`Откат к v${version.version_number}`)
      await reload()
    } catch {
      toast.error('Не удалось выполнить откат')
    }
  }

  const activeExercise =
    editing && plan
      ? (plan.plan_data.days[editing.dayIndex]?.exercises[editing.exIndex] ??
        null)
      : null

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
      toast.error(
        err.response?.data?.detail ?? 'Не удалось перегенерировать день'
      )
    } finally {
      setIsRegenerating(false)
    }
  }

  return (
    <>
      <AppShell
        title={plan ? `План от ${formatDate(plan.week_start_date)}` : 'План'}
        subtitle={
          plan
            ? `${status?.label} · ${plan.ai_model_version} · #${plan.id}`
            : undefined
        }
        role="trainer"
        userName={user?.full_name ?? ''}
        onLogout={handleLogout}
        actions={
          <button
            type="button"
            onClick={() => navigate('/dashboard/trainer')}
            className="btn-secondary btn-sm"
          >
            ← К клиентам
          </button>
        }
      >
        <ToastStack messages={toasts} onDismiss={toast.dismiss} />

        {error ? (
          <div className="space-y-3">
            <InlineAlert tone="error" title="Ошибка загрузки плана">
              {error}
            </InlineAlert>
            <button
              type="button"
              className="btn-secondary"
              onClick={() => navigate('/dashboard/trainer')}
            >
              Вернуться к клиентам
            </button>
          </div>
        ) : isLoading || !plan ? (
          <Spinner label="Загружаем план…" />
        ) : (
          <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
            <div className="space-y-4">
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                <Metric label="Тренировок" value={volume.trainingDays} />
                <Metric label="Упражнений" value={volume.exercises} />
                <Metric label="Сетов" value={volume.sets} />
                <Metric
                  label="Длительность"
                  value={volume.minutes}
                  suffix="мин"
                />
              </div>

              {warnings.length > 0 ? (
                <div className="rounded-2xl border border-amber-200 bg-amber-50/70 p-4">
                  <div className="mb-2 flex items-center gap-2 text-sm font-semibold text-amber-900">
                    <IconAlert size={16} />
                    Правила нашли {warnings.length} замечаний
                  </div>
                  <ul className="space-y-1.5 text-sm text-amber-900/90">
                    {warnings.map((warning) => (
                      <li key={warning} className="flex gap-2">
                        <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-amber-500" />
                        <span>{warning}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              ) : (
                <InlineAlert tone="success" title="Правила пройдены">
                  Скелет сплита покрыт, объём на группы в норме.
                </InlineAlert>
              )}

              {trainingDays.map((day) => (
                <DayCard
                  key={day.index}
                  day={day}
                  editable={isEditable && !busy}
                  onAdd={() =>
                    setPicker({ dayIndex: day.index, exIndex: null })
                  }
                  onEdit={(exIndex) =>
                    setEditing({ dayIndex: day.index, exIndex })
                  }
                  onReplace={(exIndex) =>
                    setPicker({ dayIndex: day.index, exIndex })
                  }
                  onDelete={(exIndex) => removeExercise(day.index, exIndex)}
                  onRegenerate={() => setRegenerateDayIndex(day.index)}
                />
              ))}

              {isEditable ? (
                <button
                  type="button"
                  onClick={() => setShowApprove(true)}
                  className="btn-primary w-full"
                  disabled={busy}
                >
                  <IconCheck size={16} />
                  Утвердить план
                </button>
              ) : (
                <InlineAlert tone="info" title="План утверждён">
                  Клиент видит эту версию. Для изменений создайте новый план.
                </InlineAlert>
              )}
            </div>

            <aside className="space-y-4 lg:sticky lg:top-24 lg:self-start">
              <div className="card p-4">
                <div className="mb-3 inline-flex rounded-lg bg-slate-100 p-1">
                  {(
                    [
                      { id: 'history', label: 'История', Icon: IconHistory },
                      {
                        id: 'comments',
                        label: 'Комментарии',
                        Icon: IconClipboard,
                      },
                    ] as const
                  ).map(({ id, label, Icon }) => (
                    <button
                      key={id}
                      type="button"
                      onClick={() => setSidebarTab(id)}
                      className={`flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition ${
                        sidebarTab === id
                          ? 'bg-white text-slate-900 shadow-sm'
                          : 'text-slate-500'
                      }`}
                    >
                      <Icon size={13} />
                      {label}
                    </button>
                  ))}
                </div>

                {sidebarTab === 'history' ? (
                  versions.length === 0 ? (
                    <p className="text-sm text-slate-500">Версий пока нет.</p>
                  ) : (
                    <ol className="relative space-y-3 border-l border-slate-200 pl-4">
                      {versions.map((version) => (
                        <li key={version.id} className="relative">
                          <span className="absolute -left-[21px] top-1.5 h-2.5 w-2.5 rounded-full border-2 border-white bg-emerald-500" />
                          <div className="flex items-center justify-between gap-2">
                            <p className="text-sm font-semibold text-slate-800">
                              v{version.version_number}
                            </p>
                            <span className="text-[11px] uppercase tracking-wide text-slate-400">
                              {version.change_source}
                            </span>
                          </div>
                          <p className="text-xs text-slate-500">
                            {formatDateTime(version.created_at)}
                          </p>
                          {version.changed_by_name ? (
                            <p className="text-xs text-slate-400">
                              {version.changed_by_name}
                            </p>
                          ) : null}
                          {isEditable ? (
                            <button
                              type="button"
                              onClick={() => revert(version)}
                              className="mt-1 text-xs font-semibold text-emerald-700 hover:underline"
                            >
                              Откатить к v{version.version_number}
                            </button>
                          ) : null}
                        </li>
                      ))}
                    </ol>
                  )
                ) : comments.length === 0 ? (
                  <p className="text-sm text-slate-500">
                    Комментариев после утверждения ещё нет.
                  </p>
                ) : (
                  <ul className="space-y-3">
                    {comments.map((comment: PlanComment) => (
                      <li
                        key={comment.id}
                        className="rounded-xl bg-slate-50 p-3"
                      >
                        <p className="text-xs font-semibold text-slate-700">
                          {comment.author_name} ·{' '}
                          {formatDateTime(comment.created_at)}
                        </p>
                        <p className="mt-1 text-sm text-slate-600">
                          {comment.comment_text}
                        </p>
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              <div className="card-muted p-4 text-xs text-slate-500">
                <p className="mb-1 flex items-center gap-1.5 font-semibold text-slate-700">
                  <IconShield size={14} />
                  Ответственность тренера
                </p>
                После утверждения клиент видит план в личном кабинете. ИИ
                готовит черновик — финальное решение и безопасность за вами.
              </div>
            </aside>
          </div>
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
          regenerateDayIndex !== null && plan
            ? plan.plan_data.days[regenerateDayIndex]
            : null
        }
        isLoading={isRegenerating}
        onCancel={() => setRegenerateDayIndex(null)}
        onSubmit={handleRegenerateDay}
      />

      <Modal
        open={showApprove}
        title="Утвердить план?"
        description="После утверждения план станет доступен клиенту, а веса упражнений обновятся."
        onClose={() => setShowApprove(false)}
        footer={
          <>
            <button
              type="button"
              className="btn-secondary"
              onClick={() => setShowApprove(false)}
            >
              Отмена
            </button>
            <button
              type="button"
              className="btn-primary"
              onClick={approve}
              disabled={busy}
            >
              {busy ? 'Утверждаем…' : 'Утвердить'}
            </button>
          </>
        }
      >
        {warnings.length > 0 ? (
          <InlineAlert tone="warning" title={`Замечаний: ${warnings.length}`}>
            <ul className="list-disc space-y-1 pl-4">
              {warnings.slice(0, 5).map((warning) => (
                <li key={warning}>{warning}</li>
              ))}
            </ul>
          </InlineAlert>
        ) : (
          <InlineAlert tone="success">
            Предупреждений нет — план готов к утверждению.
          </InlineAlert>
        )}
      </Modal>
    </>
  )
}

function Metric({
  label,
  value,
  suffix,
}: {
  label: string
  value: number
  suffix?: string
}) {
  return (
    <div className="card px-4 py-3">
      <p className="stat-label">{label}</p>
      <p className="stat-value">
        {value}
        {suffix ? (
          <span className="ml-1 text-sm font-semibold text-slate-400">
            {suffix}
          </span>
        ) : null}
      </p>
    </div>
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
    <article className="card overflow-hidden">
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        className="flex w-full items-center gap-3 px-5 py-4 text-left"
      >
        <span
          className={`grid h-10 w-10 place-items-center rounded-xl bg-gradient-to-br ${accent} text-sm font-bold text-white`}
        >
          {WEEKDAYS[day.day_of_week - 1]}
        </span>
        <span className="flex-1">
          <span className="block font-display text-base font-bold text-slate-900">
            {WEEKDAYS_FULL[day.day_of_week - 1]} · {day.focus}
          </span>
          <span className="block text-xs text-slate-500">
            {day.exercises.length} упражнений · {totalSets(day.exercises)} сетов
          </span>
        </span>
        <IconChevronDown
          size={18}
          className={`text-slate-400 transition ${open ? 'rotate-180' : ''}`}
        />
      </button>

      {open ? (
        <>
          {/* NEW: кнопка перегенерации дня через ИИ */}
          {editable ? (
            <div className="flex justify-end border-t border-slate-100 bg-slate-50/60 px-5 py-2">
              <button
                type="button"
                onClick={onRegenerate}
                className="btn-ghost btn-sm"
                title="Перегенерировать весь день через ИИ — можно с фидбеком"
              >
                <IconSparkles size={13} />
                Перегенерировать день
              </button>
            </div>
          ) : null}

          <div className="divide-y divide-slate-100 border-t border-slate-100">
            {day.exercises.map((exercise, index) => {
              const rir = parseRir(exercise.intensity_note)
              const tempo = parseTempo(exercise.intensity_note)
              return (
                <div
                  key={`${exercise.exercise_variant_id}-${index}`}
                  className="flex items-start gap-3 px-5 py-3"
                >
                  <span className="mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-lg bg-slate-100 text-xs font-bold text-slate-500">
                    {index + 1}
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="font-semibold text-slate-900">
                      {exercise.exercise_name}
                    </p>
                    <div className="mt-1 flex flex-wrap gap-1.5">
                      <span className="chip">
                        {exercise.sets} × {exercise.reps}
                      </span>
                      {rir !== null ? (
                        <span className="chip">RIR {rir}</span>
                      ) : null}
                      {tempo ? (
                        <span className="chip">темп {tempo}</span>
                      ) : null}
                      <span className="chip">{exercise.rest_sec} с отдых</span>
                      {exercise.weight_kg ? (
                        <span className="chip border-emerald-200 bg-emerald-50 text-emerald-700">
                          {exercise.weight_kg} кг
                        </span>
                      ) : null}
                    </div>
                    {exercise.rationale ? (
                      <p className="mt-1.5 text-xs leading-relaxed text-slate-500">
                        {exercise.rationale}
                      </p>
                    ) : null}
                  </div>
                  {editable ? (
                    <div className="flex shrink-0 gap-1">
                      <IconButton
                        label="Изменить"
                        onClick={() => onEdit(index)}
                      >
                        <IconEdit size={15} />
                      </IconButton>
                      <IconButton
                        label="Заменить"
                        onClick={() => onReplace(index)}
                      >
                        <IconTrending size={15} />
                      </IconButton>
                      <IconButton
                        label="Удалить"
                        onClick={() => onDelete(index)}
                        danger
                      >
                        <IconTrash size={15} />
                      </IconButton>
                    </div>
                  ) : null}
                </div>
              )
            })}
            {editable ? (
              <div className="px-5 py-3">
                <button
                  type="button"
                  onClick={onAdd}
                  className="btn-secondary btn-sm w-full"
                >
                  + Добавить упражнение
                </button>
              </div>
            ) : null}
          </div>
        </>
      ) : null}
    </article>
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
      className={`rounded-lg p-1.5 transition ${
        danger
          ? 'text-slate-400 hover:bg-rose-50 hover:text-rose-600'
          : 'text-slate-400 hover:bg-slate-100 hover:text-slate-700'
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
      <div className="relative mb-3">
        <IconSearch
          size={16}
          className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
        />
        <input
          autoFocus
          className="input pl-9"
          placeholder="Например: приседания или грудь"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
        />
      </div>
      <div className="max-h-80 space-y-1.5 overflow-y-auto pr-1">
        {loading ? (
          <Spinner label="Ищем…" />
        ) : list.length === 0 ? (
          <p className="py-6 text-center text-sm text-slate-500">
            Ничего не найдено
          </p>
        ) : (
          list.map((exercise) => {
            // При замене разрешаем выбрать даже то, что уже в плане —
            // тренер может переставить упражнение между днями.
            const isUsed = !replacing && usedIds?.has(exercise.id)
            return (
              <button
                key={exercise.id}
                type="button"
                onClick={() => !isUsed && onPick(exercise)}
                disabled={!!isUsed}
                className={`flex w-full items-center gap-3 rounded-xl border px-3 py-2.5 text-left transition ${
                  isUsed
                    ? 'cursor-not-allowed border-slate-100 bg-slate-50 opacity-60'
                    : 'border-slate-200 hover:border-emerald-300 hover:bg-emerald-50/40'
                }`}
              >
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-sm font-semibold text-slate-800">
                    {exercise.name}
                    {isUsed ? (
                      <span className="ml-2 text-[11px] font-medium text-slate-500">
                        уже в плане
                      </span>
                    ) : null}
                  </span>
                  <span className="block truncate text-xs text-slate-500">
                    {exercise.primary_muscles.join(' · ') || 'без группы'} ·{' '}
                    {LEVEL_OPTIONS[exercise.difficulty_level ?? ''] ??
                      'уровень не указан'}
                  </span>
                </span>
                <span className="text-xs text-slate-400">#{exercise.id}</span>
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
  onSave: (patch: {
    sets?: number
    reps?: string
    rest_sec?: number
    weight_kg?: number | null
  }) => void
}) {
  const [sets, setSets] = useState<number>(exercise?.sets ?? 3)
  const [reps, setReps] = useState(exercise?.reps ?? '8-12')
  const [rest, setRest] = useState<number>(exercise?.rest_sec ?? 120)
  const [weight, setWeight] = useState(
    exercise?.weight_kg ? String(exercise.weight_kg) : ''
  )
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
          <button type="button" className="btn-secondary" onClick={onClose}>
            Отмена
          </button>
          <button
            type="button"
            className="btn-primary"
            onClick={() =>
              onSave({
                sets,
                reps,
                rest_sec: rest,
                weight_kg: weight ? Number(weight) : null,
              })
            }
          >
            <IconPencil size={15} />
            Сохранить
          </button>
        </>
      }
    >
      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="label" htmlFor="sets">
            Подходы
          </label>
          <input
            id="sets"
            type="number"
            min={1}
            max={20}
            className="input"
            value={sets}
            onChange={(event) => setSets(Number(event.target.value))}
          />
        </div>
        <div>
          <label className="label" htmlFor="reps">
            Повторения
          </label>
          <input
            id="reps"
            className="input"
            value={reps}
            onChange={(event) => setReps(event.target.value)}
          />
        </div>
        <div>
          <label className="label" htmlFor="rest">
            Отдых, с
          </label>
          <input
            id="rest"
            type="number"
            min={0}
            max={600}
            step={15}
            className="input"
            value={rest}
            onChange={(event) => setRest(Number(event.target.value))}
          />
        </div>
        <div>
          <label className="label" htmlFor="weight">
            Вес, кг
          </label>
          <input
            id="weight"
            type="number"
            min={0}
            step={0.5}
            className="input"
            value={weight}
            onChange={(event) => setWeight(event.target.value)}
            placeholder="—"
          />
        </div>
      </div>
    </Modal>
  )
}
