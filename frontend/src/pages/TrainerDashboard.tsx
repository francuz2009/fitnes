import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  logout,
  getCurrentUser,
  getExercises,
  createTemplate,
  generateWorkout,
  getTrainerClients,
  getTemplates,
  assignWorkout,
} from '../api/client'
import type {
  Exercise,
  TemplateExercise,
  UserProfile,
  Client,
  WorkoutTemplate,
} from '../api/client'

export default function TrainerDashboard() {
  const navigate = useNavigate()
  const [user] = useState(() => getCurrentUser())

  const [activeTab, setActiveTab] = useState<
    'templates' | 'exercises' | 'create' | 'clients'
  >('clients')

  // Данные
  const [exercises, setExercises] = useState<Exercise[]>([])
  const [clients, setClients] = useState<Client[]>([])
  const [templates, setTemplates] = useState<WorkoutTemplate[]>([])
  const [isLoading, setIsLoading] = useState(false)

  // Состояние для создания тренировки
  const [templateName, setTemplateName] = useState('')
  const [selectedExercises, setSelectedExercises] = useState<
    TemplateExercise[]
  >([])
  const [aiPrompt, setAiPrompt] = useState('')
  const [isAiGenerating, setIsAiGenerating] = useState(false)

  // Состояние для назначения клиенту
  const [assigningClientId, setAssigningClientId] = useState<number | null>(
    null
  )
  const [selectedTemplateId, setSelectedTemplateId] = useState<number | null>(
    null
  )
  const [selectedDate, setSelectedDate] = useState('')

  useEffect(() => {
    if (!user) {
      navigate('/')
      return
    }
    loadData()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const loadData = async () => {
    setIsLoading(true)
    try {
      const [exData, clientsData, templatesData] = await Promise.all([
        getExercises(),
        getTrainerClients(),
        getTemplates(),
      ])
      setExercises(exData)
      setClients(clientsData)
      setTemplates(templatesData)
    } catch (err) {
      console.error('Ошибка загрузки данных:', err)
    } finally {
      setIsLoading(false)
    }
  }

  const handleLogout = () => {
    logout()
    navigate('/')
  }

  // ... (функции addExerciseToTemplate, removeExercise, handleAiGenerate, handleSaveTemplate остаются без изменений, как в предыдущем коде) ...
  const addExerciseToTemplate = (ex: Exercise) => {
    if (selectedExercises.find((e) => e.exercise_id === ex.id)) return
    setSelectedExercises([
      ...selectedExercises,
      { exercise_id: ex.id, sets: 3, reps: '10-12', rest_sec: 60, notes: '' },
    ])
  }

  const removeExercise = (id: number) => {
    setSelectedExercises(selectedExercises.filter((e) => e.exercise_id !== id))
  }

  const handleAiGenerate = async () => {
    if (!aiPrompt) return
    setIsAiGenerating(true)
    try {
      const mockProfile: UserProfile = {
        age: 30,
        goal: 'strength',
        workout_type: 'gym',
        fitness_per_week: 3,
        additional_sports: [],
        notes: aiPrompt,
      }
      const aiPlan = await generateWorkout(mockProfile)
      const newExercises: TemplateExercise[] = aiPlan.items.map((item) => {
        const dbEx =
          exercises.find((e) => e.id === item.exercise_id) || exercises[0]
        return {
          exercise_id: dbEx?.id || 0,
          sets: item.sets,
          reps: item.reps,
          rest_sec: item.rest_sec,
          notes: item.coach_note,
          name: dbEx ? dbEx.name : item.name,
        }
      })
      setSelectedExercises(newExercises)
      setTemplateName(aiPlan.title || 'Тренировка от ИИ')
    } catch (err) {
      alert('Ошибка генерации. Убедитесь, что Ollama запущена.')
    } finally {
      setIsAiGenerating(false)
    }
  }

  const handleSaveTemplate = async () => {
    if (!templateName || selectedExercises.length === 0) {
      alert('Заполните название и добавьте хотя бы одно упражнение')
      return
    }
    try {
      await createTemplate({
        name: templateName,
        description: 'Создано в системе',
        target_intensity: 'medium',
        exercises: selectedExercises,
        is_ai_generated: isAiGenerating,
      })
      alert('Шаблон успешно сохранен!')
      setActiveTab('templates')
      setSelectedExercises([])
      setTemplateName('')
      setAiPrompt('')
      loadData() // Перезагружаем список шаблонов
    } catch (err: any) {
      alert(
        'Ошибка сохранения: ' +
          (err.response?.data?.detail || 'Неизвестная ошибка')
      )
    }
  }

  const handleAssignWorkout = async (clientId: number) => {
    if (!selectedTemplateId || !selectedDate) {
      alert('Выберите шаблон тренировки и дату')
      return
    }
    try {
      await assignWorkout(clientId, selectedTemplateId, selectedDate)
      alert('Тренировка успешно назначена!')
      setAssigningClientId(null)
      setSelectedTemplateId(null)
      setSelectedDate('')
    } catch (err: any) {
      alert('Ошибка: ' + (err.response?.data?.detail || 'Не удалось назначить'))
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
        <div className="flex gap-2 mb-6 border-b overflow-x-auto">
          {[
            { id: 'clients', label: '👥 Мои клиенты' },
            { id: 'templates', label: '📋 Мои шаблоны' },
            { id: 'create', label: '✨ Создать тренировку' },
            { id: 'exercises', label: '📚 Библиотека' },
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id as any)}
              className={`px-4 py-2 font-medium border-b-2 transition whitespace-nowrap ${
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
          <div className="text-center py-12 text-gray-500 animate-pulse">
            Загрузка данных...
          </div>
        ) : (
          <>
            {activeTab === 'clients' && (
              <div className="space-y-4">
                <h2 className="text-xl font-bold mb-4">
                  Список клиентов ({clients.length})
                </h2>
                {clients.length === 0 ? (
                  <div className="bg-white p-6 rounded-xl border text-center text-gray-500">
                    У вас пока нет клиентов. Чтобы добавить клиента,
                    зарегистрируйте его в системе и укажите ваш ID как
                    trainer_id, или попросите администратора привязать его к
                    вам.
                  </div>
                ) : (
                  clients.map((client) => (
                    <div
                      key={client.id}
                      className="bg-white p-4 rounded-xl border shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4"
                    >
                      <div>
                        <h3 className="font-bold text-lg">
                          {client.full_name}
                        </h3>
                        <p className="text-sm text-gray-500">
                          {client.email} • Уровень:{' '}
                          {client.fitness_level || 'Не указан'}
                        </p>
                      </div>

                      {assigningClientId === client.id ? (
                        <div className="flex flex-col sm:flex-row gap-2 bg-blue-50 p-3 rounded-lg border border-blue-100 w-full md:w-auto">
                          <select
                            className="p-2 border rounded text-sm flex-1"
                            value={selectedTemplateId || ''}
                            onChange={(e) =>
                              setSelectedTemplateId(Number(e.target.value))
                            }
                          >
                            <option value="">Выберите шаблон...</option>
                            {templates.map((t) => (
                              <option key={t.id} value={t.id}>
                                {t.name}
                              </option>
                            ))}
                          </select>
                          <input
                            type="date"
                            className="p-2 border rounded text-sm"
                            value={selectedDate}
                            onChange={(e) => setSelectedDate(e.target.value)}
                          />
                          <button
                            onClick={() => handleAssignWorkout(client.id)}
                            className="bg-blue-600 text-white px-4 py-2 rounded text-sm font-semibold hover:bg-blue-700"
                          >
                            Назначить
                          </button>
                          <button
                            onClick={() => setAssigningClientId(null)}
                            className="text-gray-500 px-2 hover:text-gray-700"
                          >
                            Отмена
                          </button>
                        </div>
                      ) : (
                        <button
                          onClick={() => {
                            setAssigningClientId(client.id)
                            setSelectedDate(
                              new Date().toISOString().split('T')[0]
                            )
                          }}
                          className="bg-green-600 text-white px-4 py-2 rounded-lg text-sm font-semibold hover:bg-green-700 whitespace-nowrap"
                        >
                          📅 Назначить тренировку
                        </button>
                      )}
                    </div>
                  ))
                )}
              </div>
            )}

            {activeTab === 'templates' && (
              <div className="bg-white p-6 rounded-xl shadow-sm border">
                <h2 className="text-xl font-bold mb-4">
                  Сохраненные шаблоны ({templates.length})
                </h2>
                {templates.length === 0 ? (
                  <p className="text-gray-500">
                    Пока нет сохраненных шаблонов. Создайте первый во вкладке
                    "Создать тренировку".
                  </p>
                ) : (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    {templates.map((t) => (
                      <div
                        key={t.id}
                        className="p-4 border rounded-lg hover:shadow-md transition"
                      >
                        <div className="flex justify-between items-start">
                          <h3 className="font-bold text-lg">{t.name}</h3>
                          {t.is_ai_generated && (
                            <span className="text-xs bg-purple-100 text-purple-700 px-2 py-1 rounded">
                              С ИИ
                            </span>
                          )}
                        </div>
                        <p className="text-sm text-gray-500 mt-1">
                          {t.description}
                        </p>
                        <div className="mt-3 text-sm text-gray-600">
                          Упражнений: <strong>{t.exercises.length}</strong> •
                          Интенсивность: <strong>{t.target_intensity}</strong>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {activeTab === 'create' && (
              // ... (код вкладки 'create' остается точно таким же, как в предыдущем ответе) ...
              <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                <div className="lg:col-span-1 space-y-4">
                  <div className="bg-blue-50 p-4 rounded-xl border border-blue-100">
                    <h3 className="font-bold text-blue-800 mb-2">
                      🪄 Помощник ИИ
                    </h3>
                    <textarea
                      placeholder="Например: Клиент после баскетбола, ноги устают..."
                      value={aiPrompt}
                      onChange={(e) => setAiPrompt(e.target.value)}
                      className="w-full p-2 text-sm border rounded-lg mb-2 focus:ring-2 focus:ring-blue-500 outline-none"
                      rows={3}
                    />
                    <button
                      onClick={handleAiGenerate}
                      disabled={isAiGenerating || !aiPrompt}
                      className="w-full bg-blue-600 text-white py-2 rounded-lg text-sm font-semibold hover:bg-blue-700 disabled:opacity-50"
                    >
                      {isAiGenerating ? 'Думаю...' : 'Сгенерировать план'}
                    </button>
                  </div>
                  <div className="bg-white p-4 rounded-xl border shadow-sm">
                    <h3 className="font-bold mb-3">Добавить упражнение</h3>
                    <div className="space-y-2 max-h-96 overflow-y-auto">
                      {exercises.map((ex) => (
                        <button
                          key={ex.id}
                          onClick={() => addExerciseToTemplate(ex)}
                          className="w-full text-left p-2 text-sm border rounded hover:bg-gray-50 transition flex justify-between"
                        >
                          <span>{ex.name}</span>
                          <span className="text-xs text-gray-500 bg-gray-100 px-2 py-0.5 rounded">
                            {ex.muscle_group}
                          </span>
                        </button>
                      ))}
                    </div>
                  </div>
                </div>
                <div className="lg:col-span-2 bg-white p-6 rounded-xl shadow-sm border">
                  <input
                    type="text"
                    placeholder="Название тренировки"
                    value={templateName}
                    onChange={(e) => setTemplateName(e.target.value)}
                    className="w-full text-2xl font-bold border-b-2 border-gray-200 focus:border-blue-500 outline-none pb-2 mb-6 placeholder-gray-300"
                  />
                  {selectedExercises.length === 0 ? (
                    <div className="text-center py-12 text-gray-400 border-2 border-dashed rounded-xl">
                      Нажмите на упражнения слева или используйте ИИ
                    </div>
                  ) : (
                    <div className="space-y-3 mb-6">
                      {selectedExercises.map((item, idx) => {
                        const ex = exercises.find(
                          (e) => e.id === item.exercise_id
                        )
                        return (
                          <div
                            key={item.exercise_id}
                            className="flex items-start gap-3 p-3 bg-gray-50 rounded-lg border"
                          >
                            <span className="font-bold text-gray-400 w-6">
                              #{idx + 1}
                            </span>
                            <div className="flex-1">
                              <div className="font-semibold">
                                {ex?.name || item.name || 'Упражнение'}
                              </div>
                              <div className="flex gap-2 mt-2">
                                <input
                                  type="number"
                                  value={item.sets}
                                  onChange={(e) => {
                                    const u = [...selectedExercises]
                                    u[idx].sets = +e.target.value
                                    setSelectedExercises(u)
                                  }}
                                  className="w-16 p-1 text-sm border rounded text-center"
                                />
                                <input
                                  type="text"
                                  value={item.reps}
                                  onChange={(e) => {
                                    const u = [...selectedExercises]
                                    u[idx].reps = e.target.value
                                    setSelectedExercises(u)
                                  }}
                                  className="w-20 p-1 text-sm border rounded text-center"
                                />
                                <input
                                  type="number"
                                  value={item.rest_sec}
                                  onChange={(e) => {
                                    const u = [...selectedExercises]
                                    u[idx].rest_sec = +e.target.value
                                    setSelectedExercises(u)
                                  }}
                                  className="w-20 p-1 text-sm border rounded text-center"
                                />
                              </div>
                              <input
                                type="text"
                                value={item.notes}
                                onChange={(e) => {
                                  const u = [...selectedExercises]
                                  u[idx].notes = e.target.value
                                  setSelectedExercises(u)
                                }}
                                placeholder="Комментарий тренера"
                                className="w-full mt-2 p-1.5 text-sm border rounded bg-white"
                              />
                            </div>
                            <button
                              onClick={() => removeExercise(item.exercise_id)}
                              className="text-red-400 hover:text-red-600 p-1"
                            >
                              ✕
                            </button>
                          </div>
                        )
                      })}
                    </div>
                  )}
                  <button
                    onClick={handleSaveTemplate}
                    disabled={selectedExercises.length === 0}
                    className="w-full bg-green-600 text-white py-3 rounded-lg font-bold hover:bg-green-700 disabled:opacity-50"
                  >
                    💾 Сохранить шаблон
                  </button>
                </div>
              </div>
            )}

            {activeTab === 'exercises' && (
              <div className="bg-white p-6 rounded-xl shadow-sm border">
                <h2 className="text-xl font-bold mb-4">
                  Библиотека упражнений ({exercises.length})
                </h2>
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                  {exercises.map((ex) => (
                    <div
                      key={ex.id}
                      className="p-4 border rounded-lg hover:shadow-md transition"
                    >
                      <div className="font-bold text-lg mb-1">{ex.name}</div>
                      <div className="text-sm text-gray-500 mb-2 capitalize">
                        {ex.muscle_group} • {ex.equipment}
                      </div>
                      <p className="text-sm text-gray-600">
                        {ex.description || 'Описание отсутствует'}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </>
        )}
      </main>
    </div>
  )
}
