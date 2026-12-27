import axios from 'axios'
import type { AxiosError, InternalAxiosRequestConfig } from 'axios'

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

/**
 * Access-токен живёт только в памяти: XSS не может достать его из
 * localStorage. Возвращается после перезагрузки через refresh-куку
 * (httpOnly, недоступна скриптам) — см. `refreshSession` в auth.ts.
 */
let accessToken: string | null = null
/** Общая задача обновления: параллельные 401 не плодят запросы refresh. */
let refreshPromise: Promise<string | null> | null = null
let onSessionExpired: (() => void) | null = null

export function setAccessToken(token: string | null): void {
  accessToken = token
}

export function getAccessToken(): string | null {
  return accessToken
}

export function setSessionExpiredHandler(handler: (() => void) | null): void {
  onSessionExpired = handler
}

export const api = axios.create({
  baseURL: API_URL,
  // refresh-токен едет в httpOnly-куке — без этого браузер её не отправит.
  withCredentials: true,
})

api.interceptors.request.use((config) => {
  if (accessToken) {
    config.headers.Authorization = `Bearer ${accessToken}`
  }
  return config
})

const AUTH_ENDPOINTS_WITHOUT_REFRESH = [
  '/api/auth/login',
  '/api/auth/register',
  '/api/auth/refresh',
  '/api/auth/forgot-password',
  '/api/auth/reset-password',
  '/api/auth/verify-email',
  '/api/auth/resend-verification',
  '/api/auth/accept-invite',
]

function shouldTryRefresh(url: string | undefined): boolean {
  if (!url) return false
  return !AUTH_ENDPOINTS_WITHOUT_REFRESH.some((endpoint) => url.includes(endpoint))
}

type RetriableConfig = InternalAxiosRequestConfig & { _retried?: boolean }

api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const config = error.config as RetriableConfig | undefined
    const status = error.response?.status

    if (status !== 401 || !config || !shouldTryRefresh(config.url) || config._retried) {
      return Promise.reject(error)
    }

    config._retried = true
    refreshPromise ??= refreshAccessToken()
    const token = await refreshPromise
    refreshPromise = null

    if (!token) {
      onSessionExpired?.()
      return Promise.reject(error)
    }
    config.headers.Authorization = `Bearer ${token}`
    return api.request(config)
  }
)

/** Обмен refresh-куки на новый access-токен. null — сессия недоступна. */
async function refreshAccessToken(): Promise<string | null> {
  try {
    const { data } = await axios.post(
      `${API_URL}/api/auth/refresh`,
      {},
      { withCredentials: true }
    )
    accessToken = data.access_token as string
    return accessToken
  } catch {
    accessToken = null
    return null
  }
}

export default api
