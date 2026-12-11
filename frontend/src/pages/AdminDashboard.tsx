import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  logout,
  getCurrentUser,
  getAllClients,
  getTrainers,
  reassignClient,
  deleteClient,
} from '../api'

interface Trainer {
  id: number
  full_name: string
  email: string
}

interface ClientData {
  id: number
  full_name: string
  email: string
  trainer_id: number | null
}

export default function AdminDashboard() {
  const navigate = useNavigate()
  const user = getCurrentUser()
  const [clients, setClients] = useState<ClientData[]>([])
  const [trainers, setTrainers] = useState<Trainer[]>([])
  const [isLoading, setIsLoading] = useState(true)

  useEffect(() => {
    if (!user || user.role !== 'admin') {
      navigate('/')
      return
    }

    let isMounted = true

    const fetchData = async () => {
      try {
        const [cData, tData] = await Promise.all([
          getAllClients(),
          getTrainers(),
        ])
        if (isMounted) {
          setClients(cData)
          setTrainers(tData)
        }
      } catch (err) {
        console.error(err)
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
  }, [user, navigate])

  const handleReassign = async (clientId: number, newTrainerId: number) => {
    if (!newTrainerId) return
    try {
      await reassignClient(clientId, newTrainerId)
      alert('Клиент успешно переназначен!')
    } catch (err: unknown) {
      const error = err as { response?: { data?: { detail?: string } } }
      alert(error.response?.data?.detail || 'Ошибка')
    }
  }

  const handleDelete = async (clientId: number, clientName: string) => {
    if (
      !window.confirm(`Вы уверены, что хотите удалить клиента ${clientName}?`)
    )
      return
    try {
      await deleteClient(clientId)
      alert('Клиент удален')
    } catch (err: unknown) {
      const error = err as { response?: { data?: { detail?: string } } }
      alert(error.response?.data?.detail || 'Ошибка')
    }
  }

  const handleLogout = () => {
    logout()
    navigate('/')
  }

  if (!user) return null

  return (
    <div className="min-h-screen bg-gray-50">
      <header className="bg-white shadow-sm border-b">
        <div className="max-w-6xl mx-auto px-4 py-4 flex justify-between items-center">
          <h1 className="text-2xl font-bold text-gray-800">
            ⚙️ Панель Администратора
          </h1>
          <button
            onClick={handleLogout}
            className="text-sm text-red-600 hover:underline"
          >
            Выйти
          </button>
        </div>
      </header>
      <main className="max-w-6xl mx-auto px-4 py-8">
        <h2 className="text-xl font-bold mb-4">
          Управление клиентами ({clients.length})
        </h2>
        {isLoading ? (
          <p>Загрузка...</p>
        ) : (
          <div className="bg-white rounded-xl shadow-sm border overflow-hidden">
            <table className="w-full text-left">
              <thead className="bg-gray-50 border-b">
                <tr>
                  <th className="p-4">ФИО Клиента</th>
                  <th className="p-4">Email</th>
                  <th className="p-4">Текущий тренер</th>
                  <th className="p-4">Действия</th>
                </tr>
              </thead>
              <tbody>
                {clients.map((client) => {
                  const currentTrainer = trainers.find(
                    (t) => t.id === client.trainer_id
                  )
                  return (
                    <tr key={client.id} className="border-b hover:bg-gray-50">
                      <td className="p-4 font-medium">{client.full_name}</td>
                      <td className="p-4 text-gray-600">{client.email}</td>
                      <td className="p-4">
                        <select
                          className="border rounded p-1 text-sm"
                          defaultValue={client.trainer_id || ''}
                          onChange={(e) =>
                            handleReassign(client.id, Number(e.target.value))
                          }
                        >
                          <option value="">Без тренера</option>
                          {trainers.map((t) => (
                            <option key={t.id} value={t.id}>
                              {t.full_name}
                            </option>
                          ))}
                        </select>
                      </td>
                      <td className="p-4">
                        <span className="text-sm text-gray-500 mr-3">
                          {currentTrainer
                            ? currentTrainer.full_name
                            : 'Не назначен'}
                        </span>
                        <button
                          onClick={() =>
                            handleDelete(client.id, client.full_name)
                          }
                          className="text-red-600 hover:text-red-800 text-sm font-medium"
                        >
                          Удалить
                        </button>
                      </td>
                    </tr>
                  )
                })}
                {clients.length === 0 && (
                  <tr>
                    <td colSpan={4} className="p-4 text-center text-gray-500">
                      Клиентов пока нет
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </main>
    </div>
  )
}
