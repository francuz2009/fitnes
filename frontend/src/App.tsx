import {
  BrowserRouter as Router,
  Routes,
  Route,
  Navigate,
} from 'react-router-dom'
import { lazy, Suspense } from 'react'
import type { ReactNode } from 'react'
import AuthPage from './pages/AuthPage'
import { getCurrentUser } from './api'

// Маршруты дашбордов грузятся лениво: страница входа не тащит
// редактор планов и админ-панель в первый бандл.
const TrainerDashboard = lazy(() => import('./pages/TrainerDashboard'))
const ClientDashboard = lazy(() => import('./pages/ClientDashboard'))
const AdminDashboard = lazy(() => import('./pages/AdminDashboard'))
const PlanEditor = lazy(() => import('./pages/PlanEditor'))
const ExerciseDetail = lazy(() => import('./pages/ExerciseDetail'))

function ProtectedRoute({
  children,
  allowedRoles,
}: {
  children: ReactNode
  allowedRoles: string[]
}) {
  const user = getCurrentUser()
  if (!user) return <Navigate to="/" replace />
  if (!allowedRoles.includes(user.role)) return <Navigate to="/" replace />
  return <>{children}</>
}

function DashboardRedirect() {
  const user = getCurrentUser()
  if (!user) return <Navigate to="/" replace />
  if (user.role === 'admin') return <Navigate to="/dashboard/admin" replace />
  if (user.role === 'trainer')
    return <Navigate to="/dashboard/trainer" replace />
  if (user.role === 'client') return <Navigate to="/dashboard/client" replace />
  return <Navigate to="/" replace />
}

function PageFallback() {
  return (
    <div className="min-h-screen flex items-center justify-center text-gray-500">
      Загрузка...
    </div>
  )
}

export default function App() {
  return (
    <Router>
      <Suspense fallback={<PageFallback />}>
        <Routes>
          <Route path="/" element={<AuthPage />} />
          <Route path="/dashboard" element={<DashboardRedirect />} />
          <Route
            path="/dashboard/trainer"
            element={
              <ProtectedRoute allowedRoles={['trainer', 'admin']}>
                <TrainerDashboard />
              </ProtectedRoute>
            }
          />
          <Route
            path="/dashboard/trainer/plans/:planId"
            element={
              <ProtectedRoute allowedRoles={['trainer', 'admin']}>
                <PlanEditor />
              </ProtectedRoute>
            }
          />
          <Route
            path="/dashboard/trainer/exercises/:exerciseId"
            element={
              <ProtectedRoute allowedRoles={['trainer', 'admin']}>
                <ExerciseDetail />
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
      </Suspense>
    </Router>
  )
}
