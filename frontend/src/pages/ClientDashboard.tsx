import { useCallback, useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  getCurrentUser,
  getMyPlans,
  getPlanComments,
  getPlanDetails,
  logout,
  postPlanComment,
} from '../api'
import type { PlanComment, PlanFull, PlanSummary, PlannedExercise, TrainingDay } from '../api'
import { AppShell } from '../components/AppShell'
import { ClientTrainingProfile } from '../components/ClientTrainingProfile'
import { ToastStack } from '../components/Toast'
import { useToast } from '../components/useToast'
import { Badge, Button, Card, Progress, Text, Textarea } from '../components/ui'
import {
  IconCalendar,
  IconCheck,
  IconClock,
  IconDumbbell,
  IconShare,
  IconTrending,
} from '../components/icons'
import {
  WEEKDAYS,
  formatDate,
  formatDateTime,
  parseRir,
  planVolume,
  totalSets,
} from '../lib/plan'
import { groupPlansByMesocycle } from '../lib/plan'
import { WorkoutLogModal } from '../components/WorkoutLogModal'
import { TrainingInsights } from '../components/TrainingInsights'
import { ProgressCard } from '../components/ProgressCard'
import { SharePlanModal } from '../components/SharePlanModal'

// Сравниваем календарные даты без смещения часового пояса.
function localDayNumber(date: Date) {
  return Date.UTC(date.getFullYear(), date.getMonth(), date.getDate()) / 86400000
}

function planStartDay(plan: PlanSummary) {
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(plan.week_start_date)
  return match ? Date.UTC(Number(match[1]), Number(match[2]) - 1, Number(match[3])) / 86400000 : null
}

function preferredPlan(plans: PlanSummary[], today: number) {
  const dated = plans.flatMap((plan) => {
    const start = planStartDay(plan)
    return start === null ? [] : [{ plan, start }]
  })
  return dated.find(({ start }) => start <= today && today < start + 7)?.plan
    ?? dated.filter(({ start }) => start > today).sort((a, b) => a.start - b.start)[0]?.plan
    ?? dated.sort((a, b) => b.start - a.start)[0]?.plan
    ?? plans[0]
}

export default function ClientDashboard() {
  const [insightsVersion, setInsightsVersion] = useState(0)
  const navigate = useNavigate()
  const [user] = useState(() => getCurrentUser())
  const [toasts, toast] = useToast()

  const [plans, setPlans] = useState<PlanSummary[]>([])
  const [selected, setSelected] = useState<PlanFull | null>(null)
  const [currentPlan, setCurrentPlan] = useState<PlanFull | null>(null)
  const [logPlanId, setLogPlanId] = useState<number | null>(null)
  const [comments, setComments] = useState<PlanComment[]>([])
  const [commentText, setCommentText] = useState('')
  const [isLoading, setIsLoading] = useState(true)
  const [isSending, setIsSending] = useState(false)
  const [logDay, setLogDay] = useState<(TrainingDay & { index: number }) | null>(null)
  const [commentTarget, setCommentTarget] = useState<number | null>(null)
  const [showShare, setShowShare] = useState(false)
  const [showHistory, setShowHistory] = useState(false)

  const handleLogout = async () => {
    // Сервер отзывает refresh-сессию; переход — после ответа.
    await logout()
    navigate('/', { replace: true })
  }

  const openPlan = useCallback(
    async (planId: number) => {
      try {
        const [plan, planComments] = await Promise.all([
          getPlanDetails(planId),
          getPlanComments(planId).catch(() => []),
        ])
        setSelected(plan)
        const start = planStartDay(plan)
        const today = localDayNumber(new Date())
        if (start !== null && start <= today && today < start + 7) setCurrentPlan(plan)
        setComments(planComments)
      } catch {
        toast.error('Не удалось открыть план')
      }
    },
    [toast]
  )

  useEffect(() => {
    if (!user) return
    let cancelled = false
    getMyPlans()
      .then(async (list) => {
        if (cancelled) return
        setPlans(list)
        const initial = preferredPlan(list, localDayNumber(new Date()))
        if (initial) await openPlan(initial.id)
      })
      .catch(() => toast.error('Не удалось загрузить планы'))
      .finally(() => {
        if (!cancelled) setIsLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [user, openPlan, toast])

  const volume = planVolume(selected)
  const trainingDays = useMemo(
    () => (selected?.plan_data.days ?? []).filter((day) => day.exercises.length > 0),
    [selected]
  )
  const groups = useMemo(() => groupPlansByMesocycle(plans), [plans])

  const sendComment = async (exercise?: PlannedExercise) => {
    if (!selected || !commentText.trim()) return
    setIsSending(true)
    try {
      const created = await postPlanComment(selected.id, {
        comment_text: commentText.trim(),
        exercise_variant_id: exercise?.exercise_variant_id ?? commentTarget,
      })
      setComments((prev) => [...prev, created])
      setCommentText('')
      setCommentTarget(null)
      toast.success('Комментарий отправлен тренеру')
    } catch {
      toast.error('Не удалось отправить комментарий')
    } finally {
      setIsSending(false)
    }
  }

  if (!user) return null

  const completedDays = selected?.plan_data.completed_days ?? {}
  const doneCount = trainingDays.filter((day) => completedDays[String(day.day_of_week - 1)]).length
  const now = new Date()
  const today = localDayNumber(now)
  const start = currentPlan ? planStartDay(currentPlan) : null
  const isCurrentWeek = start !== null && start <= today && today < start + 7
  const weekday = (now.getDay() + 6) % 7 + 1
  const todayDay = isCurrentWeek ? currentPlan?.plan_data.days.find((day) => day.day_of_week === weekday && day.exercises.length > 0) : undefined
  const todayCompleted = Boolean(todayDay && currentPlan?.plan_data.completed_days?.[String(todayDay.day_of_week - 1)])

  return (
    <>
      <AppShell
        title={`Привет, ${user.full_name.split(' ')[0]}!`}
        subtitle="Здесь ваш утверждённый план: техника, объём и комментарии тренеру."
        role="client"
        userName={user.full_name}
        onLogout={handleLogout}
      >
        <ToastStack messages={toasts} onDismiss={toast.dismiss} />

        {selected ? (
          <WorkoutLogModal
            open={logDay !== null}
            planId={logPlanId ?? selected.id}
            day={logDay}
            onClose={() => { setLogDay(null); setLogPlanId(null) }}
            onSaved={async () => {
              setInsightsVersion((version) => version + 1)
              toast.success('Тренировка записана — отметка «Выполнено» появится на карточке')
              if (currentPlan && logPlanId === currentPlan.id && selected?.id !== currentPlan.id) {
                const updated = await getPlanDetails(currentPlan.id).catch(() => null)
                if (updated) setCurrentPlan(updated)
              } else if (selected) await openPlan(selected.id)
            }}
          />
        ) : null}

        <SharePlanModal
          open={showShare}
          plan={selected}
          onClose={() => setShowShare(false)}
          onNotify={(message, tone) =>
            tone === 'success' ? toast.success(message) : toast.error(message)
          }
        />

        <div className="mx-auto max-w-6xl space-y-4">
          <div className="flex flex-wrap justify-end">
            <Button variant="outline" onClick={() => setShowHistory((value) => !value)}>
              {showHistory ? 'Вернуться к тренировкам' : 'История и прогресс'}
            </Button>
          </div>
          {!showHistory && selected ? (
            <Card className="space-y-3 p-4 sm:p-6">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0">
                  <Text as="h2" variant="heading">Сегодня</Text>
                  <Text variant="body-sm" className="mt-1">
                    {todayDay ? todayDay.focus : 'На сегодня нет запланированной тренировки.'}
                  </Text>
                </div>
                {todayDay && currentPlan ? (
                  <Button onClick={() => { setLogPlanId(currentPlan.id); setLogDay({ ...todayDay, index: todayDay.day_of_week - 1 }) }}>
                    {todayCompleted ? 'Повторить тренировку' : 'Начать тренировку'}
                  </Button>
                ) : null}
              </div>
              <ProgressCard completed={doneCount} total={trainingDays.length} title="Прогресс выбранной недели" />
            </Card>
          ) : null}
          {!showHistory ? <ClientTrainingProfile /> : null}
        </div>

        {showHistory ? (
          <section aria-label="История и прогресс тренировок" className="mx-auto max-w-6xl">
            <TrainingInsights key={insightsVersion} />
          </section>
        ) : isLoading ? (
          <div className="py-16 text-center text-sm text-muted-foreground">Загружаем планы…</div>
        ) : plans.length === 0 ? (
          <Card className="flex flex-col items-center gap-2 px-6 py-12 text-center">
            <Text as="h2" variant="heading">
              Планов пока нет
            </Text>
            <Text variant="body-sm" className="max-w-sm">
              Как только тренер утвердит первую программу, она появится здесь.
            </Text>
          </Card>
        ) : (
          <div className="mx-auto grid max-w-6xl items-start gap-4 sm:gap-6 lg:grid-cols-[260px_minmax(0,1fr)]">
            <label className="block min-w-0 lg:hidden">
              <span className="mb-1 block text-sm font-semibold">Выбрать неделю</span>
              <select
                className="min-h-11 w-full rounded-lg border border-border bg-surface px-3 text-sm text-foreground"
                value={selected?.id ?? ''}
                onChange={(event) => void openPlan(Number(event.target.value))}
              >
                {!selected ? <option value="" disabled>Выберите план</option> : null}
                {groups.map((group, index) => (
                  <optgroup key={group.mesocycleId ?? `single-${index}`} label={group.mesocycleId ? `Блок ${index + 1}` : 'Планы'}>
                    {group.weeks.map((plan) => (
                      <option key={plan.id} value={plan.id}>
                        {plan.mesocycle_week ? `Неделя ${plan.mesocycle_week} · ` : ''}{formatDate(plan.week_start_date)}
                      </option>
                    ))}
                  </optgroup>
                ))}
              </select>
            </label>
            <aside className="hidden max-h-[70vh] min-w-0 space-y-3 overflow-y-auto rounded-xl border border-border/60 bg-surface p-3 lg:sticky lg:top-24 lg:block">
              <Text variant="caption" className="uppercase tracking-wide">
                Мои планы · {plans.length}
              </Text>
              {groups.map((group, idx) => (
                <div key={group.mesocycleId ?? `single-${idx}`} className="space-y-1">
                  {group.mesocycleId ? (
                    <Text variant="caption" className="px-1">
                      Блок {idx + 1} · {group.weeksDone} из {group.weeksTotal} утверждено
                    </Text>
                  ) : null}
                  {group.weeks.map((plan) => {
                    const active = selected?.id === plan.id
                    return (
                      <button
                        key={plan.id}
                        type="button"
                        onClick={() => openPlan(plan.id)}
                        aria-current={active ? 'true' : undefined}
                        className={`w-full rounded-xl border px-4 py-3 text-left transition ${
                          active
                            ? 'border-primary/60 bg-primary-soft shadow-xs'
                            : 'border-border bg-surface hover:border-primary/30'
                        }`}
                      >
                        <span className="block text-sm font-semibold text-foreground">
                          {plan.mesocycle_week ? `Неделя ${plan.mesocycle_week} · ` : ''}
                          {formatDate(plan.week_start_date)}
                        </span>
                        <span className="mt-0.5 block text-xs text-muted-foreground">
                          Утверждён {formatDate(plan.approved_at)}
                        </span>
                      </button>
                    )
                  })}
                </div>
              ))}
            </aside>

            <section className="min-w-0 space-y-4">
              {!selected ? (
                <Card className="p-8 text-center text-sm text-muted-foreground">Выберите план</Card>
              ) : (
                <>
                  <Card className="overflow-hidden">
                    <div className="flex flex-wrap items-center gap-3 workout-heading px-5 py-5 text-white">
                      <div className="min-w-0 flex-1">
                        <Text variant="caption" className="text-white/90">
                          Программа клиента
                        </Text>
                        <Text as="p" variant="display-sm" className="text-white">
                          План от {formatDate(selected.week_start_date)}
                        </Text>
                      </div>
                      <Badge tone="inverse">
                        <IconCheck size={12} /> Утверждён
                      </Badge>
                      <Button
                        variant="secondary"
                        size="sm"
                        className="text-primary"
                        leadingIcon={<IconShare size={14} />}
                        onClick={() => setShowShare(true)}
                      >
                        Поделиться
                      </Button>
                    </div>
                    <div className="grid grid-cols-2 divide-x divide-border/60 sm:grid-cols-4">
                      <Metric icon={<IconCalendar size={15} />} label="Тренировок" value={volume.trainingDays} />
                      <Metric icon={<IconDumbbell size={15} />} label="Упражнений" value={volume.exercises} />
                      <Metric icon={<IconTrending size={15} />} label="Сетов" value={volume.sets} />
                      <Metric icon={<IconClock size={15} />} label="Минут" value={volume.minutes} />
                    </div>
                    <div className="border-t border-border/60 px-5 py-3">
                      <div className="mb-1.5 flex items-center justify-between">
                        <Text variant="caption">Выполнено тренировок</Text>
                        <Text variant="mono">
                          {doneCount} / {trainingDays.length}
                        </Text>
                      </div>
                      <Progress value={doneCount} max={Math.max(1, trainingDays.length)} label="Выполнено дней" />
                    </div>
                  </Card>

                  {trainingDays.map((day) => {
                    const dayIndex = day.day_of_week - 1
                    const completion = completedDays[String(dayIndex)]
                    const isCompleted = Boolean(completion)

                    return (
                      <Card key={day.day_of_week} className="overflow-hidden">
                        <div
                          className="workout-heading flex items-center gap-3 px-5 py-3 text-white"
                        >
                          <span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-white/15 text-sm font-bold">
                            {WEEKDAYS[day.day_of_week - 1]}
                          </span>
                          <div className="flex-1">
                            <Text variant="heading" className="text-white">
                              {day.focus}
                            </Text>
                            <Text variant="caption" className="text-white/80">
                              {day.exercises.length} упражнений · {totalSets(day.exercises)} сетов
                            </Text>
                          </div>
                        </div>

                        <div className="flex flex-wrap items-center gap-3 border-b border-border/60 px-5 py-3">
                          {isCompleted ? (
                            <>
                              <Badge tone="success">
                                <IconCheck size={12} />
                                Выполнено · {formatDateTime(completion.performed_at)}
                              </Badge>
                              <Text variant="caption">{completion.exercise_count} упражнений</Text>
                              <Button
                                variant="secondary"
                                size="sm"
                                className="ml-auto"
                                onClick={() => setLogDay({ ...day, index: dayIndex })}
                              >
                                Повторить
                              </Button>
                            </>
                          ) : (
                            <Button size="sm" onClick={() => setLogDay({ ...day, index: dayIndex })}>
                              Начать тренировку
                            </Button>
                          )}
                        </div>

                        <ul className="divide-y divide-border/60">
                          {day.exercises.map((exercise, index) => {
                            const rir = parseRir(exercise.intensity_note)
                            return (
                              <li key={`${exercise.exercise_variant_id}-${index}`} className="px-5 py-3.5">
                                <div className="flex items-start gap-3">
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
                                      <Badge tone="neutral">{exercise.rest_sec} с отдых</Badge>
                                      {exercise.weight_kg ? (
                                        <Badge tone="primary">{exercise.weight_kg} кг</Badge>
                                      ) : null}
                                    </div>
                                    {exercise.rationale ? (
                                      <Text variant="body-sm" className="mt-1.5">
                                        {exercise.rationale}
                                      </Text>
                                    ) : null}
                                    <button
                                      type="button"
                                      onClick={() => {
                                        setCommentTarget(exercise.exercise_variant_id)
                                        setCommentText(`По «${exercise.exercise_name}»: `)
                                      }}
                                      className="mt-1.5 text-xs font-semibold text-primary hover:underline"
                                    >
                                      Обсудить упражнение с тренером
                                    </button>
                                  </div>
                                </div>
                              </li>
                            )
                          })}
                        </ul>
                      </Card>
                    )
                  })}

                  <Card className="p-5">
                    <Text as="h3" variant="heading">
                      Комментарий тренеру
                    </Text>
                    <Text variant="body-sm" className="mt-1">
                      Как прошла тренировка? Что было тяжело — учтём при следующей генерации.
                    </Text>
                    <div className="mt-3">
                      <Textarea
                        value={commentText}
                        onChange={(event) => setCommentText(event.target.value)}
                        rows={3}
                        placeholder="Например: тяжело дался жим лёжа, колено не беспокоило"
                        aria-label="Комментарий тренеру"
                      />
                    </div>
                    <div className="mt-3 flex justify-end">
                      <Button onClick={() => sendComment()} loading={isSending} disabled={!commentText.trim()}>
                        Отправить
                      </Button>
                    </div>

                    {comments.length > 0 ? (
                      <div className="mt-5 border-t border-border/60 pt-4">
                        <Text variant="caption" className="mb-2 uppercase tracking-wide">
                          История комментариев
                        </Text>
                        <ul className="space-y-2">
                          {comments.map((comment) => (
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
                      </div>
                    ) : null}
                  </Card>
                </>
              )}
            </section>
          </div>
        )}
      </AppShell>
    </>
  )
}

function Metric({ icon, label, value }: { icon: React.ReactNode; label: string; value: number }) {
  return (
    <div className="px-4 py-3">
      <div className="flex items-center gap-1.5 text-muted-foreground">
        {icon}
        <Text variant="caption" className="uppercase tracking-wide">
          {label}
        </Text>
      </div>
      <Text as="p" variant="display-sm" className="mt-1 tabular-nums">
        {value}
      </Text>
    </div>
  )
}
