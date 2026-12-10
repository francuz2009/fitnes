import {
  BrowserRouter as Router,
  Routes,
  Route,
  Navigate,
} from 'react-router-dom'
import AuthPage from './pages/AuthPage'
import TrainerDashboard from './pages/TrainerDashboard'
import ClientDashboard from './pages/ClientDashboard'
import AdminDashboard from './pages/AdminDashboard'
import { getCurrentUser } from './api/client'

function ProtectedRoute({
  children,
  allowedRoles,
}: {
  children: JSX.Element
  allowedRoles: string[]
}) {
  const user = getCurrentUser()
  if (!user) return <Navigate to="/" replace />
  if (!allowedRoles.includes(user.role)) {
    // Если роль не подходит, кидаем на правильный дашборд или на главную
    return <Navigate to="/" replace />
  }
  return children
}

// Компонент, который редиректит на нужный дашборд при заходе на /dashboard
function DashboardRedirect() {
  const user = getCurrentUser()
  if (!user) return <Navigate to="/" replace />

  if (user.role === 'admin') return <Navigate to="/dashboard/admin" replace />
  if (user.role === 'trainer')
    return <Navigate to="/dashboard/trainer" replace />
  if (user.role === 'client') return <Navigate to="/dashboard/client" replace />

  return <Navigate to="/" replace />
}

export default function App() {
  return (
    <Router>
      <Routes>
        <Route path="/" element={<AuthPage />} />

        {/* Точка входа /dashboard автоматически перенаправит на нужный экран */}
        <Route path="/dashboard" element={<DashboardRedirect />} />

        {/* Защищенные маршруты для конкретных ролей */}
        <Route
          path="/dashboard/trainer"
          element={
            <ProtectedRoute allowedRoles={['trainer', 'admin']}>
              <TrainerDashboard />
            </ProtectedRoute>
          }
        />

        <Route
          path="/dashboard/client"
          element={
            <ProtectedRoute allowedRoles={['client']}>
              <ClientDashboard />
            </ProtectedRoute>
          }
        />

        <Route
          path="/dashboard/admin"
          element={
            <ProtectedRoute allowedRoles={['admin']}>
              <AdminDashboard />
            </ProtectedRoute>
          }
        />

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Router>
  )
}
