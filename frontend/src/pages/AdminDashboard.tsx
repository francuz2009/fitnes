import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  logout,
  getCurrentUser,
  getAllClients,
  getTrainers,
  reassignClient,
  deleteClient,
} from '../api/client'

export default function AdminDashboard() {
  const navigate = useNavigate()
  const user = getCurrentUser()
  const [clients, setClients] = useState<any[]>([])
  const [trainers, setTrainers] = useState<any[]>([])
  const [isLoading, setIsLoading] = useState(true)

  useEffect(() => {
    if (!user || user.role !== 'admin') {
      navigate('/')
      return
    }
    loadData()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const loadData = async () => {
    setIsLoading(true)
    try {
      const [cData, tData] = await Promise.all([getAllClients(), getTrainers()])
      setClients(cData)
      setTrainers(tData)
    } catch (err) {
      console.error(err)
    } finally {
      setIsLoading(false)
    }
  }

  const handleReassign = async (clientId: number, newTrainerId: number) => {
    if (!newTrainerId) return
    try {
      await reassignClient(clientId, newTrainerId)
      alert('Клиент успешно переназначен!')
      loadData()
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Ошибка')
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
      loadData()
    } catch (err: any) {
      alert(err.response?.data?.detail || 'Ошибка')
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
