import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  logout,
  getCurrentUser,
  getPlansForClient,
  getPlanDetails,
  getPlanComments,
  postPlanComment,
} from '../api'
import type { PlanSummary, PlanFull, PlanComment } from '../api'
import { ToastStack, useToast } from '../components/Toast'

export default function ClientDashboard() {
  const navigate = useNavigate()
  const [user] = useState(() => getCurrentUser())
  const toast = useToast()

  const [plans, setPlans] = useState<PlanSummary[]>([])
  const [selectedPlan, setSelectedPlan] = useState<PlanFull | null>(null)
  const [comments, setComments] = useState<PlanComment[]>([])
  const [commentText, setCommentText] = useState('')
  const [isLoading, setIsLoading] = useState(true)

  useEffect(() => {
    if (!user) {
      navigate('/')
      return
    }
    const load = async () => {
      try {
        const all = await getPlansForClient(user.id).catch(() => [])
        const approved = all.filter((p) => p.status === 'approved')
        setPlans(approved)
        if (approved.length > 0) {
          await openPlan(approved[0].id)
        }
      } catch (e) {
        console.error(e)
      } finally {
        setIsLoading(false)
      }
    }
    load()
  }, [])

  const openPlan = async (planId: number) => {
    try {
      const [full, cm] = await Promise.all([
        getPlanDetails(planId),
        getPlanComments(planId).catch(() => []),
      ])
      setSelectedPlan(full)
      setComments(cm)
    } catch (e) {
      console.error(e)
      toast.error('Не удалось открыть план')
    }
  }

  const handleAddComment = async (variantId?: number) => {
    if (!selectedPlan || !commentText.trim()) return
    try {
      const c = await postPlanComment(selectedPlan.id, {
        comment_text: commentText.trim(),
        exercise_variant_id: variantId ?? null,
      })
      setComments((prev) => [...prev, c])
      setCommentText('')
      toast.success('Комментарий отправлен')
    } catch (e: unknown) {
      const err = e as { response?: { data?: { detail?: string } } }
      toast.error(err.response?.data?.detail ?? 'Ошибка')
    }
  }

  const handleLogout = () => {
    logout()
    navigate('/')
  }

  if (!user) return null

  return (
    <div className="min-h-screen bg-gray-50">
      <ToastStack messages={toast.messages} onDismiss={toast.dismiss} />

      <header className="bg-white border-b">
        <div className="max-w-5xl mx-auto px-4 py-4 flex justify-between items-center">
          <h1 className="text-2xl font-bold">🏋️ Мой Фитнес</h1>
          <div className="flex items-center gap-4 text-sm">
            <span className="text-gray-600">
              Привет, <strong>{user.full_name}</strong>
            </span>
            <button
              onClick={handleLogout}
              className="text-red-600 hover:underline"
            >
              Выйти
            </button>
          </div>
        </div>
      </header>

      <main className="max-w-5xl mx-auto px-4 py-8 grid grid-cols-1 lg:grid-cols-4 gap-6">
        <aside className="lg:col-span-1">
          <h2 className="font-bold mb-3">Мои планы ({plans.length})</h2>
          {isLoading ? (
            <p className="text-gray-500 text-sm">Загрузка...</p>
          ) : plans.length === 0 ? (
            <div className="bg-white border rounded p-4 text-sm text-gray-500">
              Планов пока нет. Как только тренер утвердит план — он появится
              здесь.
            </div>
          ) : (
            <ul className="space-y-2">
              {plans.map((p) => (
                <li
                  key={p.id}
                  onClick={() => openPlan(p.id)}
                  className={`p-3 rounded-lg border cursor-pointer text-sm ${
                    selectedPlan?.id === p.id
                      ? 'bg-blue-50 border-blue-300'
                      : 'bg-white hover:bg-gray-50'
                  }`}
                >
                  <div className="font-medium">
                    Неделя от{' '}
                    {new Date(p.week_start_date).toLocaleDateString('ru-RU')}
                  </div>
                  <div className="text-xs text-gray-500 mt-0.5">
                    Утверждён{' '}
                    {p.approved_at
                      ? new Date(p.approved_at).toLocaleDateString('ru-RU')
                      : '—'}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </aside>

        <section className="lg:col-span-3 space-y-4">
          {!selectedPlan ? (
            <div className="bg-white p-8 rounded-xl border text-center text-gray-500">
              Выберите план слева
            </div>
          ) : (
            <>
              <div className="bg-white p-4 rounded-xl border">
                <h2 className="text-lg font-bold">
                  План на неделю от{' '}
                  {new Date(selectedPlan.week_start_date).toLocaleDateString(
                    'ru-RU'
                  )}
                </h2>
              </div>

              {selectedPlan.plan_data.days.map((day, di) => (
                <div
                  key={di}
                  className="bg-white rounded-xl border overflow-hidden"
                >
                  <div className="bg-gray-50 px-4 py-2 border-b font-semibold">
                    День {day.day_of_week}: {day.focus}
                  </div>
                  <div className="divide-y">
                    {day.exercises.map((ex, ei) => (
                      <div key={ei} className="p-4">
                        <div className="flex justify-between items-start">
                          <div>
                            <div className="font-medium">
                              {ex.exercise_name}
                            </div>
                            <div className="text-sm text-gray-600 mt-1">
                              {ex.sets ?? '—'} подх. × {ex.reps ?? '—'}
                              {ex.weight_kg ? ` · ${ex.weight_kg} кг` : ''}
                              {ex.rest_sec ? ` · отдых ${ex.rest_sec}с` : ''}
                            </div>
                            {ex.intensity_note && (
                              <div className="text-xs text-gray-500 mt-1 italic">
                                {ex.intensity_note}
                              </div>
                            )}
                          </div>
                          <button
                            onClick={() => {
                              setCommentText('')
                              const text = window.prompt(
                                `Комментарий к «${ex.exercise_name}»:`
                              )
                              if (text) {
                                postPlanComment(selectedPlan.id, {
                                  comment_text: text,
                                  exercise_variant_id: ex.exercise_variant_id,
                                })
                                  .then((c) => {
                                    setComments((p) => [...p, c])
                                    toast.success('Комментарий добавлен')
                                  })
                                  .catch(() => toast.error('Ошибка'))
                              }
                            }}
                            className="text-xs text-blue-600 hover:underline"
                          >
                            💬 Комментировать
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              ))}

              <div className="bg-white p-4 rounded-xl border">
                <h3 className="font-bold mb-3">💬 Общий комментарий к плану</h3>
                <textarea
                  value={commentText}
                  onChange={(e) => setCommentText(e.target.value)}
                  rows={3}
                  className="w-full border rounded-lg p-2 text-sm mb-2"
                  placeholder="Как прошло? Что было тяжело?"
                />
                <button
                  onClick={() => handleAddComment()}
                  disabled={!commentText.trim()}
                  className="px-4 py-2 rounded-lg bg-blue-600 text-white text-sm font-semibold hover:bg-blue-700 disabled:opacity-50"
                >
                  Отправить тренеру
                </button>

                {comments.length > 0 && (
                  <div className="mt-4 pt-4 border-t">
                    <h4 className="text-sm font-semibold mb-2">История:</h4>
                    <ul className="space-y-2">
                      {comments.map((c) => (
                        <li
                          key={c.id}
                          className="text-sm border-l-2 border-gray-200 pl-2"
                        >
                          <div className="text-xs text-gray-500">
                            {c.author_name} ·{' '}
                            {new Date(c.created_at).toLocaleString('ru-RU')}
                          </div>
                          <div>{c.comment_text}</div>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            </>
          )}
        </section>
      </main>
    </div>
  )
}
