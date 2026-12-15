import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  logout,
  getCurrentUser,
  getExercises,
  getTrainerClients,
  getPlansForClient,
  generatePlan,
  checkTaskStatus,
} from '../api'
import type { Client, Exercise, PlanSummary, PlanPeriod } from '../api'
import { GeneratePlanModal } from '../components/GeneratePlanModal'
import { ToastStack, useToast } from '../components/Toast'

export default function TrainerDashboard() {
  const navigate = useNavigate()
  const [user] = useState(() => getCurrentUser())
  const toast = useToast()

  const [activeTab, setActiveTab] = useState<'clients' | 'exercises'>('clients')
  const [exercises, setExercises] = useState<Exercise[]>([])
  const [clients, setClients] = useState<Client[]>([])
  const [isLoading, setIsLoading] = useState(true)

  const [plansClientId, setPlansClientId] = useState<number | null>(null)
  const [plans, setPlans] = useState<PlanSummary[]>([])
  const [plansLoading, setPlansLoading] = useState(false)

  const [generatingClientId, setGeneratingClientId] = useState<number | null>(
    null
  )
  const [modalClient, setModalClient] = useState<Client | null>(null)

  useEffect(() => {
    if (!user) {
      navigate('/')
      return
    }
    const fetch = async () => {
      setIsLoading(true)
      try {
        const [ex, cl] = await Promise.all([
          getExercises(),
          getTrainerClients(),
        ])
        setExercises(ex)
        setClients(cl)
      } catch (err) {
        console.error(err)
        toast.error('Не удалось загрузить данные')
      } finally {
        setIsLoading(false)
      }
    }
    fetch()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const handleViewPlans = async (clientId: number) => {
    setPlansClientId(clientId)
    setPlansLoading(true)
    try {
      setPlans(await getPlansForClient(clientId))
    } catch (err) {
      console.error(err)
      toast.error('Не удалось загрузить планы')
    } finally {
      setPlansLoading(false)
    }
  }

  const handleGenerateSubmit = async (payload: {
    period: PlanPeriod
    focus?: string
    exercise_count?: number
    duration_minutes?: number
    weekly_sessions?: number
  }) => {
    if (!modalClient) return
    const client = modalClient
    setGeneratingClientId(client.id)
    setModalClient(null)

    try {
      const { task_id } = await generatePlan({
        client_id: client.id,
        ...payload,
      })
      toast.info(
        payload.period === 'month'
          ? 'Месячный план генерируется (3–5 мин). Следите за статусом.'
          : 'Генерация запущена. Ожидайте 30–60 сек.'
      )

      let attempts = 0
      const maxAttempts = payload.period === 'month' ? 200 : 60

      const interval = setInterval(async () => {
        attempts++
        try {
          const status = await checkTaskStatus(task_id)
          if (status.status === 'completed') {
            clearInterval(interval)
            setGeneratingClientId(null)
            const planCount = status.plan_ids?.length ?? 1
            toast.success(
              planCount > 1
                ? `Готово: ${planCount} недели. Клиент: ${client.full_name}`
                : `План успешно сгенерирован (ID: ${status.plan_id})`
            )
            if (plansClientId === client.id) handleViewPlans(client.id)
          } else if (status.status === 'failed') {
            clearInterval(interval)
            setGeneratingClientId(null)
            toast.error(`Ошибка: ${status.error ?? 'неизвестно'}`)
          } else if (attempts > maxAttempts) {
            clearInterval(interval)
            setGeneratingClientId(null)
            toast.warning('Превышено время ожидания. Проверьте планы позже.')
          }
        } catch (err) {
          console.error(err)
        }
      }, 3000)
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } } }
      toast.error(e.response?.data?.detail || 'Ошибка запуска генерации')
      setGeneratingClientId(null)
    }
  }

  const handleLogout = () => {
    logout()
    navigate('/')
  }

  const badgeFor = (status: string) => {
    const map: Record<string, string> = {
      draft_ai: 'bg-yellow-100 text-yellow-800',
      edited: 'bg-blue-100 text-blue-800',
      approved: 'bg-green-100 text-green-800',
    }
    const label: Record<string, string> = {
      draft_ai: '🤖 Черновик',
      edited: '✏️ Отредактирован',
      approved: '✅ Утверждён',
    }
    return (
      <span
        className={`px-2 py-1 text-xs rounded font-medium ${map[status] ?? 'bg-gray-100 text-gray-800'}`}
      >
        {label[status] ?? status}
      </span>
    )
  }

  if (!user) return null

  return (
    <div className="min-h-screen bg-gray-50">
      <ToastStack messages={toast.messages} onDismiss={toast.dismiss} />

      <header className="bg-white border-b sticky top-0 z-10">
        <div className="max-w-6xl mx-auto px-4 py-4 flex justify-between items-center">
          <h1 className="text-2xl font-bold text-gray-800">
            🏋️ Fitness AI Pro
          </h1>
          <div className="flex items-center gap-4 text-sm">
            <span className="text-gray-600">
              Тренер: <strong>{user.full_name}</strong>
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

      <main className="max-w-6xl mx-auto px-4 py-8">
        <div className="flex gap-2 mb-6 border-b">
          {[
            { id: 'clients' as const, label: '👥 Мои клиенты' },
            { id: 'exercises' as const, label: '📚 Библиотека' },
          ].map((t) => (
            <button
              key={t.id}
              onClick={() => setActiveTab(t.id)}
              className={`px-4 py-2 font-medium border-b-2 ${
                activeTab === t.id
                  ? 'border-blue-600 text-blue-600'
                  : 'border-transparent text-gray-500 hover:text-gray-700'
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>

        {isLoading ? (
          <div className="text-center py-12 text-gray-500">Загрузка...</div>
        ) : activeTab === 'clients' ? (
          <div className="space-y-4">
            <h2 className="text-xl font-bold">Клиенты ({clients.length})</h2>
            {clients.length === 0 ? (
              <div className="bg-white p-6 rounded-xl border text-center text-gray-500">
                У вас пока нет клиентов.
              </div>
            ) : (
              clients.map((c) => (
                <div
                  key={c.id}
                  className="bg-white rounded-xl border shadow-sm"
                >
                  <div className="p-4 flex flex-col md:flex-row md:items-center justify-between gap-4">
                    <div className="flex items-center gap-3">
                      <div className="w-10 h-10 rounded-full bg-blue-100 text-blue-700 flex items-center justify-center font-bold">
                        {c.full_name
                          .split(' ')
                          .map((s) => s[0])
                          .join('')
                          .slice(0, 2)
                          .toUpperCase()}
                      </div>
                      <div>
                        <h3 className="font-bold text-lg">{c.full_name}</h3>
                        <p className="text-sm text-gray-500">
                          {c.email} • {c.fitness_level ?? 'уровень не указан'}
                          {c.weekly_sessions
                            ? ` • ${c.weekly_sessions} трен./нед.`
                            : ''}
                        </p>
                      </div>
                    </div>
                    <div className="flex gap-2">
                      <button
                        onClick={() => handleViewPlans(c.id)}
                        className="px-4 py-2 rounded-lg bg-gray-100 text-gray-700 text-sm font-semibold hover:bg-gray-200"
                      >
                        📋 Планы
                      </button>
                      <button
                        onClick={() => setModalClient(c)}
                        disabled={generatingClientId === c.id}
                        className="px-4 py-2 rounded-lg bg-purple-600 text-white text-sm font-semibold hover:bg-purple-700 disabled:opacity-50"
                      >
                        {generatingClientId === c.id
                          ? '⏳ Генерация...'
                          : '🪄 Создать план'}
                      </button>
                    </div>
                  </div>

                  {plansClientId === c.id && (
                    <div className="p-4 border-t bg-gray-50">
                      <h4 className="font-semibold text-sm mb-3">Планы:</h4>
                      {plansLoading ? (
                        <p className="text-sm text-gray-500">Загрузка...</p>
                      ) : plans.length === 0 ? (
                        <p className="text-sm text-gray-500 italic">
                          Планов нет. Нажмите «Создать план».
                        </p>
                      ) : (
                        <div className="space-y-2">
                          {plans.map((p) => (
                            <div
                              key={p.id}
                              onClick={() =>
                                navigate(`/dashboard/trainer/plans/${p.id}`)
                              }
                              className="flex items-center justify-between p-3 bg-white rounded-lg border hover:shadow-sm cursor-pointer"
                            >
                              <div>
                                <div className="font-medium text-sm">
                                  План #{p.id} • неделя от{' '}
                                  {new Date(
                                    p.week_start_date
                                  ).toLocaleDateString('ru-RU')}
                                </div>
                                <div className="text-xs text-gray-500 mt-0.5">
                                  {new Date(p.created_at).toLocaleString(
                                    'ru-RU'
                                  )}{' '}
                                  • {p.ai_model_version}
                                </div>
                              </div>
                              {badgeFor(p.status)}
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              ))
            )}
          </div>
        ) : (
          <div className="bg-white p-6 rounded-xl border shadow-sm">
            <h2 className="text-xl font-bold mb-4">
              Библиотека упражнений ({exercises.length})
            </h2>
            {exercises.length === 0 ? (
              <p className="text-gray-500">Пока нет упражнений.</p>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                {exercises.map((ex) => (
                  <div
                    key={ex.id}
                    className="p-4 border rounded-lg hover:shadow-md transition"
                  >
                    <div className="font-bold text-lg mb-1">{ex.name}</div>
                    <div className="text-xs text-gray-500 mb-2">
                      {ex.is_canonical ? '📘 Канон' : '🔀 Вариант'}
                    </div>
                    <div className="text-sm text-gray-600">
                      Мышцы: {ex.primary_muscles.join(', ') || '—'}
                    </div>
                    <div className="text-sm text-gray-600">
                      Инвентарь: {ex.equipment.join(', ') || '—'}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </main>

      <GeneratePlanModal
        open={modalClient !== null}
        clientName={modalClient?.full_name ?? ''}
        defaultWeeklySessions={modalClient?.weekly_sessions ?? undefined}
        onCancel={() => setModalClient(null)}
        onSubmit={handleGenerateSubmit}
      />
    </div>
  )
}
