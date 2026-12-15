import { useEffect, useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import {
  getPlanDetails,
  updatePlan,
  approvePlan,
  deleteExercise,
  replaceExercise,
  addExercise,
  getPlanVersions,
  revertPlanToVersion,
  getPlanComments,
  getExercises,
} from '../api'
import type {
  PlanFull,
  PlannedExercise,
  TrainingDay,
  PlanVersionSummary,
  PlanComment,
  Exercise,
} from '../api'
import { ApproveWarningModal } from '../components/WarningModal'
import { ToastStack, useToast } from '../components/Toast'

export default function PlanEditor() {
  const { planId } = useParams<{ planId: string }>()
  const navigate = useNavigate()
  const toast = useToast()
  const numericId = planId ? Number(planId) : null

  const [plan, setPlan] = useState<PlanFull | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [isSaving, setIsSaving] = useState(false)
  const [isApproving, setIsApproving] = useState(false)
  const [showApproveModal, setShowApproveModal] = useState(false)

  const [versions, setVersions] = useState<PlanVersionSummary[]>([])
  const [comments, setComments] = useState<PlanComment[]>([])
  const [exercises, setExercises] = useState<Exercise[]>([])

  useEffect(() => {
    if (!numericId) return
    let mounted = true
    const load = async () => {
      try {
        const [p, v, c, ex] = await Promise.all([
          getPlanDetails(numericId),
          getPlanVersions(numericId).catch(() => []),
          getPlanComments(numericId).catch(() => []),
          getExercises().catch(() => []),
        ])
        if (!mounted) return
        setPlan(p)
        setVersions(v)
        setComments(c)
        setExercises(ex)
      } catch (e) {
        console.error(e)
        toast.error('Не удалось загрузить план')
        navigate('/dashboard/trainer')
      } finally {
        if (mounted) setIsLoading(false)
      }
    }
    load()
    return () => {
      mounted = false
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [numericId])

  const isEditable = plan !== null && plan.status !== 'approved'

  const handleExerciseChange = <K extends keyof PlannedExercise>(
    dayIndex: number,
    exIndex: number,
    field: K,
    value: PlannedExercise[K]
  ) => {
    if (!plan) return
    const updated: PlanFull = {
      ...plan,
      plan_data: {
        ...plan.plan_data,
        days: plan.plan_data.days.map((d, di) =>
          di !== dayIndex
            ? d
            : {
                ...d,
                exercises: d.exercises.map((e, ei) =>
                  ei !== exIndex ? e : { ...e, [field]: value }
                ),
              }
        ),
      },
    }
    setPlan(updated)
  }

  const handleSave = async () => {
    if (!plan || !numericId) return
    setIsSaving(true)
    try {
      await updatePlan(numericId, plan.plan_data)
      toast.success('Изменения сохранены')
      const fresh = await getPlanDetails(numericId)
      setPlan(fresh)
      const v = await getPlanVersions(numericId).catch(() => [])
      setVersions(v)
    } catch (e: unknown) {
      const err = e as { response?: { data?: { detail?: string } } }
      toast.error(err.response?.data?.detail ?? 'Ошибка при сохранении')
    } finally {
      setIsSaving(false)
    }
  }

  const handleDelete = async (dayIndex: number, exIndex: number) => {
    if (!numericId) return
    if (!window.confirm('Удалить это упражнение?')) return
    try {
      const newPlanData = await deleteExercise(numericId, dayIndex, exIndex)
      setPlan((p) =>
        p ? { ...p, plan_data: newPlanData, status: 'edited' } : p
      )
      toast.success('Упражнение удалено')
      setVersions(await getPlanVersions(numericId).catch(() => []))
    } catch (e: unknown) {
      const err = e as { response?: { data?: { detail?: string } } }
      toast.error(err.response?.data?.detail ?? 'Ошибка удаления')
    }
  }

  const handleReplace = async (dayIndex: number, exIndex: number) => {
    if (!numericId) return
    const newIdStr = window.prompt(
      'Введите ID упражнения-замены (из библиотеки):'
    )
    if (!newIdStr) return
    const newId = Number(newIdStr)
    if (!Number.isFinite(newId)) {
      toast.error('ID должен быть числом')
      return
    }
    try {
      const newPlanData = await replaceExercise(numericId, dayIndex, exIndex, {
        new_variant_id: newId,
        reason: 'Заменено тренером',
      })
      setPlan((p) =>
        p ? { ...p, plan_data: newPlanData, status: 'edited' } : p
      )
      toast.success('Упражнение заменено')
      setVersions(await getPlanVersions(numericId).catch(() => []))
    } catch (e: unknown) {
      const err = e as { response?: { data?: { detail?: string } } }
      toast.error(err.response?.data?.detail ?? 'Ошибка замены')
    }
  }

  const handleAdd = async (dayIndex: number) => {
    if (!numericId) return
    const idStr = window.prompt('Введите ID упражнения для добавления:')
    if (!idStr) return
    const variantId = Number(idStr)
    if (!Number.isFinite(variantId)) {
      toast.error('ID должен быть числом')
      return
    }
    try {
      const newPlanData = await addExercise(numericId, dayIndex, {
        exercise_variant_id: variantId,
        sets: 3,
        reps: '10-12',
      })
      setPlan((p) =>
        p ? { ...p, plan_data: newPlanData, status: 'edited' } : p
      )
      toast.success('Упражнение добавлено')
      setVersions(await getPlanVersions(numericId).catch(() => []))
    } catch (e: unknown) {
      const err = e as { response?: { data?: { detail?: string } } }
      toast.error(err.response?.data?.detail ?? 'Ошибка добавления')
    }
  }

  const handleConfirmApprove = async () => {
    if (!numericId) return
    setIsApproving(true)
    try {
      const res = await approvePlan(numericId)
      toast.success('План утверждён и отправлен клиенту')
      const pct = (res.diff_stats as { change_percentage?: number } | null)
        ?.change_percentage
      if (pct !== undefined) {
        toast.info(`Правок тренера: ${pct.toFixed(1)}%`)
      }
      setShowApproveModal(false)
      const fresh = await getPlanDetails(numericId)
      setPlan(fresh)
      setVersions(await getPlanVersions(numericId).catch(() => []))
    } catch (e: unknown) {
      const err = e as { response?: { data?: { detail?: string } } }
      toast.error(err.response?.data?.detail ?? 'Ошибка утверждения')
    } finally {
      setIsApproving(false)
    }
  }

  const handleRevert = async (versionId: number, versionNumber: number) => {
    if (!numericId) return
    if (
      !window.confirm(
        `Откатить к версии v${versionNumber}? Текущее состояние сохранится как новая версия.`
      )
    )
      return
    try {
      await revertPlanToVersion(numericId, versionId)
      toast.success(`Откачено к v${versionNumber}`)
      const fresh = await getPlanDetails(numericId)
      setPlan(fresh)
      setVersions(await getPlanVersions(numericId).catch(() => []))
    } catch (e: unknown) {
      const err = e as { response?: { data?: { detail?: string } } }
      toast.error(err.response?.data?.detail ?? 'Ошибка отката')
    }
  }

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center text-gray-500">
        Загрузка плана...
      </div>
    )
  }
  if (!plan) return null

  const warnings = plan.plan_data.warnings ?? []
  const totalExercises = plan.plan_data.days.reduce(
    (n, d) => n + d.exercises.length,
    0
  )

  return (
    <div className="min-h-screen bg-gray-50 pb-12">
      <ToastStack messages={toast.messages} onDismiss={toast.dismiss} />

      <header className="bg-white border-b sticky top-0 z-10">
        <div className="max-w-6xl mx-auto px-4 py-4 flex flex-wrap justify-between items-center gap-3">
          <div className="flex items-center gap-4">
            <button
              onClick={() => navigate('/dashboard/trainer')}
              className="text-gray-600 hover:text-gray-900 font-medium"
            >
              ← Назад
            </button>
            <h1 className="text-xl font-bold">План #{plan.id}</h1>
            <span
              className={`px-2 py-1 text-xs rounded font-medium ${
                plan.status === 'draft_ai'
                  ? 'bg-yellow-100 text-yellow-800'
                  : plan.status === 'edited'
                    ? 'bg-blue-100 text-blue-800'
                    : 'bg-green-100 text-green-800'
              }`}
            >
              {plan.status === 'draft_ai'
                ? 'Черновик'
                : plan.status === 'edited'
                  ? 'Отредактирован'
                  : 'Утверждён'}
            </span>
          </div>
          <div className="flex gap-2">
            <button
              onClick={handleSave}
              disabled={isSaving || !isEditable}
              className="px-4 py-2 rounded-lg bg-gray-100 text-gray-700 font-medium hover:bg-gray-200 disabled:opacity-50"
            >
              {isSaving ? 'Сохранение...' : '💾 Сохранить'}
            </button>
            <button
              onClick={() => setShowApproveModal(true)}
              disabled={!isEditable}
              className="px-4 py-2 rounded-lg bg-green-600 text-white font-semibold hover:bg-green-700 disabled:opacity-50"
            >
              ✅ Утвердить
            </button>
          </div>
        </div>
      </header>

      <main className="max-w-6xl mx-auto px-4 py-8 grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-6">
          {/* Метаданные */}
          <div className="bg-white p-6 rounded-xl border space-y-3">
            <div className="text-sm text-gray-500 flex gap-3 flex-wrap">
              <span>🤖 {plan.ai_model_version}</span>
              <span>•</span>
              <span>{new Date(plan.created_at).toLocaleString('ru-RU')}</span>
              <span>•</span>
              <span>{totalExercises} упражнений</span>
            </div>

            {plan.plan_data.agent_notes && (
              <div className="bg-blue-50 border border-blue-100 p-4 rounded-lg">
                <h3 className="font-semibold text-blue-800 text-sm mb-1">
                  💡 Комментарий ИИ
                </h3>
                <p className="text-blue-900 text-sm">
                  {plan.plan_data.agent_notes}
                </p>
              </div>
            )}

            {warnings.length > 0 && (
              <div className="bg-red-50 border border-red-100 p-4 rounded-lg">
                <h3 className="font-semibold text-red-800 text-sm mb-2">
                  ⚠️ Warnings ({warnings.length})
                </h3>
                <ul className="list-disc list-inside text-sm text-red-900 space-y-1">
                  {warnings.map((w, i) => (
                    <li key={i}>{w}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>

          {/* Дни */}
          {plan.plan_data.days.map((day: TrainingDay, di: number) => (
            <div
              key={di}
              className="bg-white rounded-xl border overflow-hidden"
            >
              <div className="bg-gray-50 px-5 py-3 border-b flex justify-between items-center">
                <h3 className="font-bold">
                  День {day.day_of_week}: {day.focus}
                </h3>
                <span className="text-sm text-gray-500">
                  {day.exercises.length} упражнений
                </span>
              </div>
              <div className="divide-y">
                {day.exercises.map((ex: PlannedExercise, ei: number) => (
                  <div key={ei} className="p-5">
                    <div className="flex justify-between items-start gap-3 mb-3">
                      <div>
                        <h4 className="font-bold">{ex.exercise_name}</h4>
                        <p className="text-xs text-gray-500 italic mt-0.5">
                          {ex.rationale}
                        </p>
                      </div>
                      {isEditable && (
                        <div className="flex gap-1 shrink-0">
                          <button
                            onClick={() => handleReplace(di, ei)}
                            className="text-xs px-2 py-1 rounded border hover:bg-gray-50"
                            title="Заменить"
                          >
                            🔀
                          </button>
                          <button
                            onClick={() => handleDelete(di, ei)}
                            className="text-xs px-2 py-1 rounded border border-red-200 text-red-600 hover:bg-red-50"
                            title="Удалить"
                          >
                            🗑️
                          </button>
                        </div>
                      )}
                    </div>
                    <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                      <Field label="Подходы">
                        <input
                          type="number"
                          value={ex.sets ?? ''}
                          disabled={!isEditable}
                          onChange={(e) =>
                            handleExerciseChange(
                              di,
                              ei,
                              'sets',
                              e.target.value ? +e.target.value : null
                            )
                          }
                          className="w-full px-2 py-1 border rounded text-center disabled:bg-gray-50"
                        />
                      </Field>
                      <Field label="Повторы">
                        <input
                          type="text"
                          value={ex.reps ?? ''}
                          disabled={!isEditable}
                          onChange={(e) =>
                            handleExerciseChange(
                              di,
                              ei,
                              'reps',
                              e.target.value || null
                            )
                          }
                          className="w-full px-2 py-1 border rounded text-center disabled:bg-gray-50"
                        />
                      </Field>
                      <Field label="Вес (кг)">
                        <input
                          type="number"
                          step={0.5}
                          value={ex.weight_kg ?? ''}
                          disabled={!isEditable}
                          onChange={(e) =>
                            handleExerciseChange(
                              di,
                              ei,
                              'weight_kg',
                              e.target.value ? +e.target.value : null
                            )
                          }
                          className="w-full px-2 py-1 border rounded text-center disabled:bg-gray-50"
                        />
                      </Field>
                      <Field label="Отдых (сек)">
                        <input
                          type="number"
                          value={ex.rest_sec ?? ''}
                          disabled={!isEditable}
                          onChange={(e) =>
                            handleExerciseChange(
                              di,
                              ei,
                              'rest_sec',
                              e.target.value ? +e.target.value : null
                            )
                          }
                          className="w-full px-2 py-1 border rounded text-center disabled:bg-gray-50"
                        />
                      </Field>
                    </div>
                    <div className="mt-3">
                      <Field label="Интенсивность / заметка">
                        <input
                          type="text"
                          value={ex.intensity_note ?? ''}
                          disabled={!isEditable}
                          onChange={(e) =>
                            handleExerciseChange(
                              di,
                              ei,
                              'intensity_note',
                              e.target.value || null
                            )
                          }
                          className="w-full px-2 py-1 border rounded disabled:bg-gray-50"
                          placeholder="RPE 6, контроль техники..."
                        />
                      </Field>
                    </div>
                  </div>
                ))}
              </div>
              {isEditable && (
                <div className="p-3 bg-gray-50 border-t">
                  <button
                    onClick={() => handleAdd(di)}
                    className="text-sm text-blue-600 hover:underline"
                  >
                    + Добавить упражнение в день {day.day_of_week}
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>

        {/* Правая колонка */}
        <aside className="space-y-6">
          {/* Версии */}
          <div className="bg-white rounded-xl border p-4">
            <h3 className="font-bold mb-3 text-sm">📜 История версий</h3>
            {versions.length === 0 ? (
              <p className="text-sm text-gray-500">Нет истории</p>
            ) : (
              <ul className="space-y-2 max-h-80 overflow-y-auto">
                {versions.map((v) => (
                  <li
                    key={v.id}
                    className="text-sm flex justify-between items-start gap-2 py-1"
                  >
                    <div className="flex-1 min-w-0">
                      <div className="font-medium">
                        v{v.version_number} · {v.change_source}
                      </div>
                      <div className="text-xs text-gray-500 truncate">
                        {v.changed_by_name ?? '—'} ·{' '}
                        {new Date(v.created_at).toLocaleString('ru-RU')}
                      </div>
                      {v.reason && (
                        <div className="text-xs text-gray-400 italic truncate">
                          {v.reason}
                        </div>
                      )}
                    </div>
                    {isEditable &&
                      v.version_number !== versions[0]?.version_number && (
                        <button
                          onClick={() => handleRevert(v.id, v.version_number)}
                          className="text-xs text-blue-600 hover:underline shrink-0"
                        >
                          ↺
                        </button>
                      )}
                  </li>
                ))}
              </ul>
            )}
          </div>

          {/* Комментарии */}
          <div className="bg-white rounded-xl border p-4">
            <h3 className="font-bold mb-3 text-sm">
              💬 Комментарии ({comments.length})
            </h3>
            {comments.length === 0 ? (
              <p className="text-sm text-gray-500">
                {plan.status === 'approved'
                  ? 'Комментариев пока нет'
                  : 'Появятся после утверждения'}
              </p>
            ) : (
              <ul className="space-y-2 max-h-60 overflow-y-auto">
                {comments.map((c) => (
                  <li
                    key={c.id}
                    className="text-sm border-l-2 border-blue-200 pl-2"
                  >
                    <div className="text-xs text-gray-500">
                      {c.author_name} · {c.author_role}
                    </div>
                    <div>{c.comment_text}</div>
                    {c.exercise_variant_id && (
                      <div className="text-xs text-gray-400">
                        к упражнению #{c.exercise_variant_id}
                      </div>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </div>
        </aside>
      </main>

      <ApproveWarningModal
        open={showApproveModal}
        warnings={warnings}
        onCancel={() => setShowApproveModal(false)}
        onConfirm={handleConfirmApprove}
        isLoading={isApproving}
      />
    </div>
  )
}

function Field({
  label,
  children,
}: {
  label: string
  children: React.ReactNode
}) {
  return (
    <div>
      <label className="block text-xs text-gray-500 mb-1">{label}</label>
      {children}
    </div>
  )
}
