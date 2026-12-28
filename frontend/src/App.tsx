import {
  BrowserRouter as Router,
  Routes,
  Route,
  Navigate,
  useLocation,
  useNavigate,
} from 'react-router-dom'
import { lazy, Suspense, useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import AuthPage from './pages/AuthPage'
import ForgotPasswordPage from './pages/ForgotPasswordPage'
import SetPasswordPage from './pages/SetPasswordPage'
import VerifyEmailPage from './pages/VerifyEmailPage'
import { getCurrentUser, restoreSession, setSessionExpiredHandler } from './api'

// Маршруты дашбордов грузятся лениво: страница входа не тащит
// редактор планов и админ-панель в первый бандл.
const TrainerDashboard = lazy(() => import('./pages/TrainerDashboard'))
const ClientDashboard = lazy(() => import('./pages/ClientDashboard'))
const AdminDashboard = lazy(() => import('./pages/AdminDashboard'))
const PlanEditor = lazy(() => import('./pages/PlanEditor'))
const ExerciseDetail = lazy(() => import('./pages/ExerciseDetail'))

// Повторный запуск эффекта в StrictMode использует тот же запрос.
let initialSession: ReturnType<typeof restoreSession> | undefined
function initializeSession() {
  return initialSession ??= restoreSession().catch((error: unknown) => {
    initialSession = undefined
    throw error
  })
}

function ClientSessionRecovery({ onRecovered }: { onRecovered: () => void }) {
  const location = useLocation()
  const navigate = useNavigate()
  const [message, setMessage] = useState('')
  const [loading, setLoading] = useState(false)
  const from = location.pathname + location.search + location.hash

  const retry = async () => {
    setLoading(true)
    setMessage('')
    try {
      const user = await restoreSession()
      if (user) onRecovered()
      else setMessage('Сессия завершена. Войдите снова, чтобы продолжить.')
    } catch {
      setMessage('Сервер недоступен. Попробуйте ещё раз.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-4 p-4 text-center">
      <h1 className="text-xl font-semibold">Восстановление страницы</h1>
      <p>{message || 'Не удалось восстановить сессию. Повторите попытку или войдите снова.'}</p>
      <div className="flex flex-wrap justify-center gap-3">
        <button type="button" disabled={loading} onClick={() => void retry()}
          className="rounded-lg bg-primary px-4 py-2 text-primary-foreground disabled:opacity-60">
          {loading ? 'Проверка...' : 'Повторить'}
        </button>
        <button type="button" onClick={() => navigate('/', { replace: true, state: { from } })}
          className="rounded-lg border border-border px-4 py-2">
          Войти
        </button>
      </div>
    </main>
  )
}

function SessionExpiryRedirect({ expired, onHandled, children }: {
  expired: boolean
  onHandled: () => void
  children: ReactNode
}) {
  const location = useLocation()
  const navigate = useNavigate()
  useEffect(() => {
    if (!expired || location.pathname.startsWith('/dashboard/client')) return
    if (location.pathname.startsWith('/dashboard')) {
      navigate('/', { replace: true, state: { from: location.pathname + location.search + location.hash } })
    }
    onHandled()
  }, [expired, location, navigate, onHandled])
  if (expired && location.pathname.startsWith('/dashboard/client')) {
    return <ClientSessionRecovery onRecovered={onHandled} />
  }
  return children
}

function ProtectedRoute({
  children,
  allowedRoles,
}: {
  children: ReactNode
  allowedRoles: string[]
}) {
  const user = getCurrentUser()
  const location = useLocation()
  const [, refreshRoute] = useState(0)
  if (!user && allowedRoles.length === 1 && allowedRoles[0] === 'client') {
    return <ClientSessionRecovery onRecovered={() => refreshRoute((value) => value + 1)} />
  }
  if (!user) return <Navigate to="/" replace state={{ from: location.pathname + location.search + location.hash }} />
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
  // Access-токен живёт в памяти, поэтому после перезагрузки сессию
  // восстанавливаем по refresh-куке, прежде чем рисовать маршруты.
  const [isSessionReady, setSessionReady] = useState(false)
  const [sessionExpired, setSessionExpired] = useState(false)
  const [connectionError, setConnectionError] = useState(false)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let active = true
    setSessionExpiredHandler(() => {
      if (active) setSessionExpired(true)
    })
    initializeSession()
      .then(() => {
        if (active) setSessionReady(true)
      })
      .catch(() => {
        if (active) setConnectionError(true)
      })
    return () => {
      active = false
      setSessionExpiredHandler(null)
    }
  }, [attempt])

  if (connectionError) return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-4 p-4 text-center">
      <p>Не удалось подключиться к серверу. Проверьте соединение и повторите попытку.</p>
      <button type="button" className="rounded-lg bg-primary px-4 py-2 text-primary-foreground"
        onClick={() => { setConnectionError(false); setAttempt((value) => value + 1) }}>
        Повторить
      </button>
    </div>
  )
  if (!isSessionReady) return <PageFallback />

  return (
    <Router>
      <SessionExpiryRedirect expired={sessionExpired} onHandled={() => setSessionExpired(false)}>
      <Suspense fallback={<PageFallback />}>
        <Routes>
          <Route path="/" element={<AuthPage />} />
          <Route path="/verify-email" element={<VerifyEmailPage />} />
          <Route path="/forgot-password" element={<ForgotPasswordPage />} />
          <Route path="/reset-password" element={<SetPasswordPage mode="reset" />} />
          <Route path="/invite" element={<SetPasswordPage mode="invite" />} />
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
      </SessionExpiryRedirect>
    </Router>
  )
}
