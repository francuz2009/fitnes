import { useNavigate } from 'react-router-dom'
import { logout, getCurrentUser } from '../api/client'

export default function ClientDashboard() {
  const navigate = useNavigate()
  const user = getCurrentUser()

  const handleLogout = () => {
    logout()
    navigate('/')
  }

  if (!user) return null

  return (
    <div className="min-h-screen bg-gray-50">
      <header className="bg-white shadow-sm border-b">
        <div className="max-w-4xl mx-auto px-4 py-4 flex justify-between items-center">
          <h1 className="text-2xl font-bold text-gray-800">🏋️ Мой Фитнес</h1>
          <button
            onClick={handleLogout}
            className="text-sm text-red-600 hover:underline"
          >
            Выйти
          </button>
        </div>
      </header>
      <main className="max-w-4xl mx-auto px-4 py-8">
        <div className="bg-white p-8 rounded-2xl shadow-sm border text-center">
          <h2 className="text-3xl font-bold text-gray-800 mb-4">
            Привет, {user.full_name}!
          </h2>
          <p className="text-gray-600 mb-6">
            Здесь будут отображаться ваши тренировки, назначенные тренером, и
            графики вашего прогресса (веса, повторения).
          </p>
          <div className="inline-block p-4 bg-green-50 text-green-700 rounded-lg border border-green-200">
            Статус: <strong>Активный клиент</strong>
          </div>
        </div>
      </main>
    </div>
  )
}
