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
import type {
  PlanComment,
  PlanFull,
  PlanSummary,
  PlannedExercise,
  TrainingDay,
} from '../api'
import { AppShell, EmptyState, Spinner } from '../components/AppShell'
import { ToastStack } from '../components/Toast'
import { useToast } from '../components/useToast'
import {
  IconCalendar,
  IconCheck,
  IconClock,
  IconDumbbell,
  IconTrending,
} from '../components/icons'
import {
  WEEKDAYS,
  focusAccent,
  formatDate,
  formatDateTime,
  parseRir,
  planVolume,
  totalSets,
} from '../lib/plan'
import { WorkoutLogModal } from '../components/WorkoutLogModal'
import { groupPlansByMesocycle } from '../lib/plan'
import { MesocycleGroup } from '../components/MesocycleGroup'

export default function ClientDashboard() {
  const navigate = useNavigate()
  const [user] = useState(() => getCurrentUser())
  const [toasts, toast] = useToast()

  const [plans, setPlans] = useState<PlanSummary[]>([])
  const [selected, setSelected] = useState<PlanFull | null>(null)
  const [comments, setComments] = useState<PlanComment[]>([])
  const [commentText, setCommentText] = useState('')
  const [isLoading, setIsLoading] = useState(true)
  const [isSending, setIsSending] = useState(false)
  const [logDay, setLogDay] = useState<
    (TrainingDay & { index: number }) | null
  >(null)
  const [loggedSessionIds, setLoggedSessionIds] = useState<Set<string>>(
    new Set()
  )

  const handleLogout = () => {
    logout()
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
        setComments(planComments)
      } catch {
        toast.error('Не удалось открыть план')
      }
    },
    [toast]
  )

  useEffect(() => {
    if (!user) {
      navigate('/', { replace: true })
      return
    }
    let cancelled = false
    getMyPlans()
      .then(async (list) => {
        if (cancelled) return
        setPlans(list)
        if (list.length > 0) await openPlan(list[0].id)
      })
      .catch(() => toast.error('Не удалось загрузить планы'))
      .finally(() => {
        if (!cancelled) setIsLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [user, navigate, openPlan, toast])

  const volume = planVolume(selected)
  const trainingDays = useMemo(
    () =>
      (selected?.plan_data.days ?? []).filter(
        (day) => day.exercises.length > 0
      ),
    [selected]
  )

  const sendComment = async (exercise?: PlannedExercise) => {
    if (!selected || !commentText.trim()) return
    setIsSending(true)
    try {
      const created = await postPlanComment(selected.id, {
        comment_text: commentText.trim(),
        exercise_variant_id: exercise?.exercise_variant_id ?? null,
      })
      setComments((prev) => [...prev, created])
      setCommentText('')
      toast.success('Комментарий отправлен тренеру')
    } catch {
      toast.error('Не удалось отправить комментарий')
    } finally {
      setIsSending(false)
    }
  }

  if (!user) return null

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
            planId={selected.id}
            day={logDay}
            onClose={() => setLogDay(null)}
            onSaved={async () => {
              toast.success(
                'Тренировка записана — отметка «Выполнено» появится на карточке'
              )
              if (selected) await openPlan(selected.id)
            }}
          />
        ) : null}

        {isLoading ? (
          <Spinner label="Загружаем планы…" />
        ) : plans.length === 0 ? (
          <EmptyState
            title="Планов пока нет"
            description="Как только тренер утвердит первую программу, она появится здесь."
          />
        ) : (
          <div className="grid gap-6 lg:grid-cols-[280px_minmax(0,1fr)]">
            <aside className="space-y-2">
              <p className="label">Мои планы · {plans.length}</p>
              {groupPlansByMesocycle(plans).map((group, idx) => (
                <div key={group.mesocycleId ?? `single-${idx}`}>
                  {group.mesocycleId ? (
                    <p className="mb-1 text-xs font-semibold text-slate-400">
                      Блок {idx + 1}
                    </p>
                  ) : null}
                  {group.weeks.map((plan) => {
                    const active = selected?.id === plan.id
                    return (
                      <button
                        key={plan.id}
                        type="button"
                        onClick={() => openPlan(plan.id)}
                        className={`mb-1 w-full rounded-xl border px-4 py-3 text-left transition ${
                          active
                            ? 'border-emerald-400 bg-emerald-50/70 shadow-sm'
                            : 'border-slate-200 bg-white hover:border-slate-300'
                        }`}
                      >
                        <span className="block text-sm font-semibold text-slate-800">
                          {plan.mesocycle_week
                            ? `Неделя ${plan.mesocycle_week} · `
                            : ''}
                          {formatDate(plan.week_start_date)}
                        </span>
                        <span className="mt-0.5 block text-xs text-slate-500">
                          Утверждён {formatDate(plan.approved_at)}
                        </span>
                      </button>
                    )
                  })}
                </div>
              ))}
            </aside>
            <section className="space-y-4">
              {!selected ? (
                <EmptyState title="Выберите план" />
              ) : (
                <>
                  <div className="card overflow-hidden">
                    <div className="flex flex-wrap items-center gap-3 bg-gradient-to-r from-emerald-600 to-teal-700 px-5 py-5 text-white">
                      <div className="flex-1">
                        <p className="text-xs uppercase tracking-wide text-emerald-100">
                          Программа клиента
                        </p>
                        <p className="font-display text-xl font-extrabold">
                          План от {formatDate(selected.week_start_date)}
                        </p>
                      </div>
                      <span className="badge bg-white/15 text-white ring-1 ring-white/25">
                        <IconCheck size={12} /> Утверждён
                      </span>
                    </div>
                    <div className="grid grid-cols-2 gap-px bg-slate-100 sm:grid-cols-4">
                      <Metric
                        icon={<IconCalendar size={15} />}
                        label="Тренировок"
                        value={volume.trainingDays}
                      />
                      <Metric
                        icon={<IconDumbbell size={15} />}
                        label="Упражнений"
                        value={volume.exercises}
                      />
                      <Metric
                        icon={<IconTrending size={15} />}
                        label="Сетов"
                        value={volume.sets}
                      />
                      <Metric
                        icon={<IconClock size={15} />}
                        label="Минут"
                        value={volume.minutes}
                      />
                    </div>
                  </div>

                  {trainingDays.map((day) => {
                    const dayIndex = day.day_of_week - 1
                    const completion =
                      selected.plan_data.completed_days?.[String(dayIndex)]
                    const isCompleted = !!completion

                    return (
                      <article
                        key={day.day_of_week}
                        className="card overflow-hidden"
                      >
                        <div
                          className={`flex items-center gap-3 bg-gradient-to-r px-5 py-3 text-white ${
                            focusAccent[day.focus] ??
                            'from-slate-500 to-slate-700'
                          }`}
                        >
                          <span className="grid h-9 w-9 place-items-center rounded-xl bg-white/15 text-sm font-bold">
                            {WEEKDAYS[day.day_of_week - 1]}
                          </span>
                          <div>
                            <p className="font-display text-base font-bold">
                              {day.focus}
                            </p>
                            <p className="text-xs text-white/80">
                              {day.exercises.length} упражнений ·{' '}
                              {totalSets(day.exercises)} сетов
                            </p>
                          </div>
                        </div>

                        <div className="flex flex-wrap items-center gap-3 border-b border-slate-100 px-5 py-3">
                          {isCompleted ? (
                            <>
                              <span className="badge inline-flex items-center gap-1 bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200">
                                <IconCheck size={12} />
                                Выполнено ·{' '}
                                {formatDateTime(completion.performed_at)}
                              </span>
                              <span className="text-xs text-slate-500">
                                {completion.exercise_count} упражнений
                              </span>
                              <button
                                type="button"
                                onClick={() =>
                                  setLogDay({ ...day, index: dayIndex })
                                }
                                className="btn-secondary btn-sm ml-auto"
                              >
                                Повторить
                              </button>
                            </>
                          ) : (
                            <button
                              type="button"
                              onClick={() =>
                                setLogDay({ ...day, index: dayIndex })
                              }
                              className="btn-primary btn-sm"
                            >
                              🏋️ Начать тренировку
                            </button>
                          )}
                        </div>

                        <ul className="divide-y divide-slate-100">
                          {day.exercises.map((exercise, index) => {
                            const rir = parseRir(exercise.intensity_note)
                            return (
                              <li
                                key={`${exercise.exercise_variant_id}-${index}`}
                                className="px-5 py-3.5"
                              >
                                <div className="flex items-start gap-3">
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
                                      <span className="chip">
                                        {exercise.rest_sec} с отдых
                                      </span>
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
                                    <button
                                      type="button"
                                      onClick={() =>
                                        setCommentText(
                                          `По «${exercise.exercise_name}»: `
                                        )
                                      }
                                      className="mt-1.5 text-xs font-semibold text-emerald-700 hover:underline"
                                    >
                                      Обсудить упражнение с тренером
                                    </button>
                                  </div>
                                </div>
                              </li>
                            )
                          })}
                        </ul>
                      </article>
                    )
                  })}
                  <article className="card p-5">
                    <h3 className="font-display text-base font-bold text-slate-900">
                      Комментарий тренеру
                    </h3>
                    <p className="mt-1 text-sm text-slate-500">
                      Как прошла тренировка? Что было тяжело — учтём при
                      следующей генерации.
                    </p>
                    <textarea
                      value={commentText}
                      onChange={(event) => setCommentText(event.target.value)}
                      rows={3}
                      className="input mt-3 resize-none"
                      placeholder="Например: тяжело дался жим лёжа, колено не беспокоило"
                    />
                    <div className="mt-3 flex justify-end">
                      <button
                        type="button"
                        onClick={() => sendComment()}
                        disabled={!commentText.trim() || isSending}
                        className="btn-primary"
                      >
                        {isSending ? 'Отправляем…' : 'Отправить'}
                      </button>
                    </div>

                    {comments.length > 0 ? (
                      <div className="mt-5 border-t border-slate-100 pt-4">
                        <p className="label">История комментариев</p>
                        <ul className="space-y-3">
                          {comments.map((comment) => (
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
                      </div>
                    ) : null}
                  </article>
                </>
              )}
            </section>
          </div>
        )}
      </AppShell>
    </>
  )
}

function Metric({
  icon,
  label,
  value,
}: {
  icon: React.ReactNode
  label: string
  value: number
}) {
  return (
    <div className="bg-white px-4 py-3">
      <div className="flex items-center gap-1.5 text-slate-400">
        {icon}
        <span className="text-[11px] font-semibold uppercase tracking-wide">
          {label}
        </span>
      </div>
      <p className="mt-1 text-xl font-extrabold tabular-nums text-slate-900">
        {value}
      </p>
    </div>
  )
}
