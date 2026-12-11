import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  logout,
  getCurrentUser,
  getExercises,
  getTrainerClients,
  getPlansForClient,
  triggerPlanGeneration,
  checkTaskStatus,
} from '../api'
import type { Exercise, Client, PlanSummary } from '../api'

export default function TrainerDashboard() {
  const navigate = useNavigate()

  // ИСПРАВЛЕНИЕ 1: Ленивая инициализация. Функция вызывается только ОДИН раз при монтировании.
  // Ссылка на объект user остается стабильной и не вызывает перезапуск эффектов.
  const [user] = useState(() => getCurrentUser())

  const [activeTab, setActiveTab] = useState<'clients' | 'exercises'>('clients')

  const [exercises, setExercises] = useState<Exercise[]>([])
  const [clients, setClients] = useState<Client[]>([])
  const [isLoading, setIsLoading] = useState(false)

  const [plansClientId, setPlansClientId] = useState<number | null>(null)
  const [plans, setPlans] = useState<PlanSummary[]>([])
  const [plansLoading, setPlansLoading] = useState(false)
  const [generatingClientId, setGeneratingClientId] = useState<number | null>(
    null
  )

  // ИСПРАВЛЕНИЕ 2: Пустой массив зависимостей [].
  // Эффект сработает ровно один раз при загрузке компонента.
  useEffect(() => {
    if (!user) {
      navigate('/')
      return
    }

    const fetchInitialData = async () => {
      setIsLoading(true)
      try {
        const [exData, clientsData] = await Promise.all([
          getExercises(),
          getTrainerClients(),
        ])
        setExercises(exData)
        setClients(clientsData)
      } catch (err) {
        console.error('Ошибка загрузки:', err)
      } finally {
        setIsLoading(false)
      }
    }

    fetchInitialData()
  }, [])

  const handleViewPlans = async (clientId: number) => {
    setPlansClientId(clientId)
    setPlansLoading(true)
    try {
      const plansData = await getPlansForClient(clientId)
      setPlans(plansData)
    } catch (err) {
      console.error(err)
      alert('Не удалось загрузить планы')
    } finally {
      setPlansLoading(false)
    }
  }

  const handleGeneratePlan = async (clientId: number) => {
    if (
      !window.confirm(
        'Запустить ИИ-генерацию недельного плана? Это займет 10-30 секунд.'
      )
    )
      return

    setGeneratingClientId(clientId)
    try {
      const { task_id } = await triggerPlanGeneration(clientId)

      let attempts = 0
      const pollInterval = setInterval(async () => {
        attempts++
        try {
          const status = await checkTaskStatus(task_id)
          if (status.status === 'completed') {
            clearInterval(pollInterval)
            alert(`✅ План успешно сгенерирован! ID: ${status.plan_id}`)
            setGeneratingClientId(null)
            handleViewPlans(clientId)
          } else if (status.status === 'failed') {
            clearInterval(pollInterval)
            alert(`❌ Ошибка генерации: ${status.error}`)
            setGeneratingClientId(null)
          } else if (attempts > 60) {
            clearInterval(pollInterval)
            alert('⏱️ Превышено время ожидания. Проверьте планы позже.')
            setGeneratingClientId(null)
          }
        } catch (err) {
          console.error(err)
        }
      }, 3000)
    } catch (err: unknown) {
      const error = err as { response?: { data?: { detail?: string } } }
      alert(
        'Ошибка запуска: ' +
          (error.response?.data?.detail || 'Неизвестная ошибка')
      )
      setGeneratingClientId(null)
    }
  }

  const handleLogout = () => {
    logout()
    navigate('/')
  }

  const getStatusBadge = (status: string) => {
    switch (status) {
      case 'draft_ai':
        return (
          <span className="px-2 py-1 text-xs bg-yellow-100 text-yellow-800 rounded">
            🤖 Черновик ИИ
          </span>
        )
      case 'edited':
        return (
          <span className="px-2 py-1 text-xs bg-blue-100 text-blue-800 rounded">
            ✏️ Отредактирован
          </span>
        )
      case 'approved':
        return (
          <span className="px-2 py-1 text-xs bg-green-100 text-green-800 rounded">
            ✅ Утвержден
          </span>
        )
      default:
        return (
          <span className="px-2 py-1 text-xs bg-gray-100 text-gray-800 rounded">
            {status}
          </span>
        )
    }
  }

  if (!user) return null

  return (
    <div className="min-h-screen bg-gray-50">
      <header className="bg-white shadow-sm border-b sticky top-0 z-10">
        <div className="max-w-6xl mx-auto px-4 py-4 flex justify-between items-center">
          <h1 className="text-2xl font-bold text-gray-800">
            🏋️ Fitness AI Pro
          </h1>
          <div className="flex items-center gap-4">
            <span className="text-sm text-gray-600">
              Тренер: <strong>{user.full_name}</strong>
            </span>
            <button
              onClick={handleLogout}
              className="text-sm text-red-600 hover:underline"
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
            { id: 'exercises' as const, label: '📚 Библиотека упражнений' },
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`px-4 py-2 font-medium border-b-2 transition ${
                activeTab === tab.id
                  ? 'border-blue-600 text-blue-600'
                  : 'border-transparent text-gray-500 hover:text-gray-700'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {isLoading ? (
          <div className="text-center py-12 text-gray-500">Загрузка...</div>
        ) : (
          <>
            {activeTab === 'clients' && (
              <div className="space-y-4">
                <h2 className="text-xl font-bold mb-4">
                  Клиенты ({clients.length})
                </h2>
                {clients.length === 0 ? (
                  <div className="bg-white p-6 rounded-xl border text-center text-gray-500">
                    У вас пока нет клиентов.
                  </div>
                ) : (
                  clients.map((client) => (
                    <div
                      key={client.id}
                      className="bg-white p-4 rounded-xl border shadow-sm"
                    >
                      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
                        <div>
                          <h3 className="font-bold text-lg">
                            {client.full_name}
                          </h3>
                          <p className="text-sm text-gray-500">
                            {client.email} • Уровень:{' '}
                            {client.fitness_level || 'Не указан'}
                          </p>
                        </div>
                        <div className="flex gap-2">
                          <button
                            onClick={() => handleViewPlans(client.id)}
                            className="bg-blue-600 text-white px-4 py-2 rounded-lg text-sm font-semibold hover:bg-blue-700"
                          >
                            📋 Планы
                          </button>
                          <button
                            onClick={() => handleGeneratePlan(client.id)}
                            disabled={generatingClientId === client.id}
                            className="bg-purple-600 text-white px-4 py-2 rounded-lg text-sm font-semibold hover:bg-purple-700 disabled:opacity-50"
                          >
                            {generatingClientId === client.id
                              ? '⏳ Генерация...'
                              : '🪄 Создать план ИИ'}
                          </button>
                        </div>
                      </div>

                      {plansClientId === client.id && (
                        <div className="mt-4 pt-4 border-t">
                          <h4 className="font-semibold mb-3">Планы клиента:</h4>
                          {plansLoading ? (
                            <p className="text-sm text-gray-500">Загрузка...</p>
                          ) : plans.length === 0 ? (
                            <p className="text-sm text-gray-500 italic">
                              Планов пока нет. Нажмите "Создать план ИИ", чтобы
                              сгенерировать первый.
                            </p>
                          ) : (
                            <div className="space-y-2">
                              {plans.map((plan) => (
                                <div
                                  key={plan.id}
                                  className="flex items-center justify-between p-3 bg-gray-50 rounded-lg border hover:shadow-sm transition cursor-pointer"
                                  onClick={() =>
                                    navigate(
                                      `/dashboard/trainer/plans/${plan.id}`
                                    )
                                  }
                                >
                                  <div>
                                    <div className="font-medium">
                                      План #{plan.id} • Неделя от{' '}
                                      {new Date(
                                        plan.week_start_date
                                      ).toLocaleDateString('ru-RU')}
                                    </div>
                                    <div className="text-xs text-gray-500 mt-1">
                                      Создан:{' '}
                                      {new Date(plan.created_at).toLocaleString(
                                        'ru-RU'
                                      )}{' '}
                                      • Модель: {plan.ai_model_version}
                                    </div>
                                  </div>
                                  {getStatusBadge(plan.status)}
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
            )}

            {activeTab === 'exercises' && (
              <div className="bg-white p-6 rounded-xl shadow-sm border">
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
                        <div className="text-sm text-gray-600 mb-2">
                          Мышцы:{' '}
                          {Array.isArray(ex.primary_muscles)
                            ? ex.primary_muscles.join(', ')
                            : '—'}
                        </div>
                        <div className="text-sm text-gray-600">
                          Инвентарь:{' '}
                          {Array.isArray(ex.equipment)
                            ? ex.equipment.join(', ')
                            : '—'}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </>
        )}
      </main>
    </div>
  )
}
