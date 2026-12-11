import { useState, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { getPlanDetails, updatePlan, approvePlan } from '../api'
import type { PlanFull, TrainingDay, PlannedExercise } from '../api'

export default function PlanEditor() {
  const { planId } = useParams<{ planId: string }>()
  const navigate = useNavigate()

  const [plan, setPlan] = useState<PlanFull | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [isSaving, setIsSaving] = useState(false)

  useEffect(() => {
    if (!planId) return

    let isMounted = true

    const fetchData = async () => {
      try {
        const data = await getPlanDetails(Number(planId))
        if (isMounted) {
          setPlan(data)
        }
      } catch (err) {
        console.error(err)
        if (isMounted) {
          alert('Не удалось загрузить план')
          navigate('/dashboard/trainer')
        }
      } finally {
        if (isMounted) {
          setIsLoading(false)
        }
      }
    }

    fetchData()

    return () => {
      isMounted = false
    }
  }, [planId, navigate])

  const handleExerciseChange = <K extends keyof PlannedExercise>(
    dayIndex: number,
    exerciseIndex: number,
    field: K,
    value: PlannedExercise[K]
  ) => {
    if (!plan) return

    const updatedPlan = { ...plan }
    const updatedDays = [...updatedPlan.plan_data.days]
    const updatedDay = { ...updatedDays[dayIndex] }
    const updatedExercises = [...updatedDay.exercises]
    const updatedExercise = { ...updatedExercises[exerciseIndex] }

    updatedExercise[field] = value

    updatedExercises[exerciseIndex] = updatedExercise
    updatedDay.exercises = updatedExercises
    updatedDays[dayIndex] = updatedDay
    updatedPlan.plan_data.days = updatedDays

    setPlan(updatedPlan)
  }

  const handleSave = async () => {
    if (!plan || !planId) return
    setIsSaving(true)
    try {
      await updatePlan(Number(planId), plan.plan_data)
      alert('✅ Изменения сохранены!')
      setPlan({ ...plan, status: 'edited' })
    } catch (err) {
      console.error(err)
      alert('Ошибка при сохранении')
    } finally {
      setIsSaving(false)
    }
  }

  const handleApprove = async () => {
    if (!planId) return
    if (
      !window.confirm(
        'Вы уверены, что хотите утвердить этот план? Клиент сразу его увидит.'
      )
    )
      return

    try {
      await approvePlan(Number(planId))
      alert('🎉 План успешно утвержден и отправлен клиенту!')
      navigate('/dashboard/trainer')
    } catch (err) {
      console.error(err)
      alert('Ошибка при утверждении плана')
    }
  }

  if (isLoading) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center">
        <div className="text-gray-500">Загрузка плана...</div>
      </div>
    )
  }

  if (!plan) return null

  const warnings = plan.plan_data.warnings || []
  const agentNotes = plan.plan_data.agent_notes

  return (
    <div className="min-h-screen bg-gray-50 pb-12">
      <header className="bg-white shadow-sm border-b sticky top-0 z-10">
        <div className="max-w-5xl mx-auto px-4 py-4 flex justify-between items-center">
          <div className="flex items-center gap-4">
            <button
              onClick={() => navigate('/dashboard/trainer')}
              className="text-gray-600 hover:text-gray-900 font-medium"
            >
              ← Назад к клиентам
            </button>
            <h1 className="text-xl font-bold text-gray-800">
              Редактор плана #{plan.id}
            </h1>
            <span
              className={`px-2 py-1 text-xs rounded ${
                plan.status === 'draft_ai'
                  ? 'bg-yellow-100 text-yellow-800'
                  : plan.status === 'edited'
                    ? 'bg-blue-100 text-blue-800'
                    : 'bg-green-100 text-green-800'
              }`}
            >
              {plan.status === 'draft_ai'
                ? 'Черновик ИИ'
                : plan.status === 'edited'
                  ? 'Отредактирован'
                  : 'Утвержден'}
            </span>
          </div>

          <div className="flex gap-3">
            <button
              onClick={handleSave}
              disabled={isSaving || plan.status === 'approved'}
              className="px-4 py-2 bg-gray-100 text-gray-700 rounded-lg font-medium hover:bg-gray-200 disabled:opacity-50"
            >
              {isSaving ? 'Сохранение...' : '💾 Сохранить изменения'}
            </button>
            <button
              onClick={handleApprove}
              disabled={plan.status === 'approved'}
              className="px-4 py-2 bg-green-600 text-white rounded-lg font-medium hover:bg-green-700 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              ✅ Утвердить план
            </button>
          </div>
        </div>
      </header>

      <main className="max-w-5xl mx-auto px-4 py-8 space-y-6">
        <div className="bg-white p-6 rounded-xl shadow-sm border space-y-4">
          <div className="flex items-center gap-2 text-sm text-gray-500">
            <span>
              🤖 Модель: <strong>{plan.ai_model_version}</strong>
            </span>
            <span>•</span>
            <span>
              Создан: {new Date(plan.created_at).toLocaleString('ru-RU')}
            </span>
          </div>

          {agentNotes && (
            <div className="bg-blue-50 border border-blue-100 p-4 rounded-lg">
              <h3 className="font-semibold text-blue-800 mb-1">
                💡 Комментарий ИИ-агента:
              </h3>
              <p className="text-blue-900 text-sm">{agentNotes}</p>
            </div>
          )}

          {warnings.length > 0 && (
            <div className="bg-red-50 border border-red-100 p-4 rounded-lg">
              <h3 className="font-semibold text-red-800 mb-2">
                ⚠️ Предупреждения Rule Engine:
              </h3>
              <ul className="list-disc list-inside text-red-900 text-sm space-y-1">
                {warnings.map((warning, idx) => (
                  <li key={idx}>{warning}</li>
                ))}
              </ul>
            </div>
          )}
        </div>

        <div className="space-y-6">
          {plan.plan_data.days.map((day: TrainingDay, dayIndex: number) => (
            <div
              key={dayIndex}
              className="bg-white rounded-xl shadow-sm border overflow-hidden"
            >
              <div className="bg-gray-50 px-6 py-4 border-b flex justify-between items-center">
                <h3 className="font-bold text-lg text-gray-800">
                  День {day.day_of_week}: {day.focus}
                </h3>
                <span className="text-sm text-gray-500">
                  {day.exercises.length} упражнений
                </span>
              </div>

              <div className="divide-y">
                {day.exercises.map(
                  (exercise: PlannedExercise, exIndex: number) => (
                    <div
                      key={exIndex}
                      className="p-6 hover:bg-gray-50 transition"
                    >
                      <div className="flex flex-col lg:flex-row lg:items-start gap-4">
                        <div className="flex-1">
                          <h4 className="font-bold text-gray-900 text-lg mb-1">
                            {exercise.exercise_name}
                          </h4>
                          <p className="text-sm text-gray-500 italic mb-3">
                            {exercise.rationale}
                          </p>
                        </div>

                        <div className="flex flex-wrap gap-3 lg:gap-4">
                          <div className="w-20">
                            <label className="block text-xs font-medium text-gray-500 mb-1">
                              Подходы
                            </label>
                            <input
                              type="number"
                              value={exercise.sets ?? ''}
                              onChange={(e) =>
                                handleExerciseChange(
                                  dayIndex,
                                  exIndex,
                                  'sets',
                                  Number(e.target.value)
                                )
                              }
                              className="w-full px-3 py-2 border rounded-lg text-center focus:ring-2 focus:ring-blue-500 outline-none"
                            />
                          </div>

                          <div className="w-24">
                            <label className="block text-xs font-medium text-gray-500 mb-1">
                              Повторы
                            </label>
                            <input
                              type="text"
                              value={exercise.reps ?? ''}
                              onChange={(e) =>
                                handleExerciseChange(
                                  dayIndex,
                                  exIndex,
                                  'reps',
                                  e.target.value
                                )
                              }
                              className="w-full px-3 py-2 border rounded-lg text-center focus:ring-2 focus:ring-blue-500 outline-none"
                              placeholder="напр. 10-12"
                            />
                          </div>

                          <div className="flex-1 min-w-[200px]">
                            <label className="block text-xs font-medium text-gray-500 mb-1">
                              Комментарий / Интенсивность
                            </label>
                            <input
                              type="text"
                              value={exercise.intensity_note ?? ''}
                              onChange={(e) =>
                                handleExerciseChange(
                                  dayIndex,
                                  exIndex,
                                  'intensity_note',
                                  e.target.value
                                )
                              }
                              className="w-full px-3 py-2 border rounded-lg focus:ring-2 focus:ring-blue-500 outline-none"
                              placeholder="Например: легкий вес, контроль техники"
                            />
                          </div>
                        </div>
                      </div>
                    </div>
                  )
                )}
              </div>
            </div>
          ))}
        </div>
      </main>
    </div>
  )
}
