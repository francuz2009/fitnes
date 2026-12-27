import { isAxiosError } from 'axios'
import api, {
  api as axiosApi,
  getAccessToken,
  setAccessToken,
} from './client'
import type { UserPayload } from './types'

export interface AuthResult {
  user: UserPayload
  accessToken: string
  expiresIn: number
}

export interface PasswordPolicy {
  min_length: number
  max_length: number
  classes_required: number
  blocked_common: boolean
}

export interface MessageResponse {
  message: string
}

/** Профиль пользователя хранится отдельно от токена: сам токен не персистим. */
const USER_KEY = 'auth_user'

function persistUser(user: UserPayload | null): void {
  if (user) localStorage.setItem(USER_KEY, JSON.stringify(user))
  else localStorage.removeItem(USER_KEY)
}

function applyAuth(data: { access_token: string; user: UserPayload; expires_in: number }): AuthResult {
  setAccessToken(data.access_token)
  persistUser(data.user)
  return { user: data.user, accessToken: data.access_token, expiresIn: data.expires_in }
}

export async function login(email: string, password: string): Promise<AuthResult> {
  const { data } = await api.post('/api/auth/login', { email, password })
  return applyAuth(data)
}

export async function register(
  email: string,
  password: string,
  fullName: string,
  trainerId: number
): Promise<MessageResponse> {
  // Токен не выдаётся: сначала нужно подтвердить почту по ссылке из письма.
  const { data } = await api.post('/api/auth/register', {
    email,
    password,
    full_name: fullName,
    role: 'client',
    trainer_id: trainerId,
  })
  return data as MessageResponse
}

/**
 * Восстановление сессии после перезагрузки страницы.
 * Access-токена в памяти нет — берём его по refresh-куке.
 */
export async function restoreSession(): Promise<UserPayload | null> {
  try {
    const { data } = await api.post('/api/auth/refresh')
    applyAuth(data)
    return data.user as UserPayload
  } catch (error) {
    if (!isAxiosError(error) || !error.response || ![401, 403].includes(error.response.status)) throw error
    setAccessToken(null)
    persistUser(null)
    return null
  }
}

export async function logout(): Promise<void> {
  try {
    await api.post('/api/auth/logout')
  } catch {
    // Сервер недоступен — сессию на клиенте всё равно сбрасываем.
  }
  setAccessToken(null)
  persistUser(null)
}

export async function verifyEmail(token: string): Promise<MessageResponse> {
  const { data } = await api.post('/api/auth/verify-email', { token })
  return data as MessageResponse
}

export async function resendVerification(email: string): Promise<MessageResponse> {
  const { data } = await api.post('/api/auth/resend-verification', { email })
  return data as MessageResponse
}

export async function requestPasswordReset(email: string): Promise<MessageResponse> {
  const { data } = await api.post('/api/auth/forgot-password', { email })
  return data as MessageResponse
}

export async function resetPassword(token: string, password: string): Promise<MessageResponse> {
  const { data } = await api.post('/api/auth/reset-password', { token, password })
  return data as MessageResponse
}

export async function acceptInvite(token: string, password: string): Promise<MessageResponse> {
  const { data } = await api.post('/api/auth/accept-invite', { token, password })
  return data as MessageResponse
}

export async function changePassword(
  currentPassword: string,
  newPassword: string
): Promise<MessageResponse> {
  const { data } = await api.post('/api/auth/change-password', {
    current_password: currentPassword,
    new_password: newPassword,
  })
  return data as MessageResponse
}

export async function getPasswordPolicy(): Promise<PasswordPolicy> {
  // Политику можно получать и без авторизации.
  const { data } = await axiosApi.get('/api/auth/password-policy')
  return data as PasswordPolicy
}

/** Данные пользователя для отрисовки UI (без обращения к сети). */
export function getCurrentUser(): UserPayload | null {
  const raw = localStorage.getItem(USER_KEY)
  if (!raw) return null
  try {
    return JSON.parse(raw) as UserPayload
  } catch {
    return null
  }
}

/** Есть ли валидная сессия сейчас — без проверки срока жизни токена. */
export function hasSession(): boolean {
  return getAccessToken() !== null
}
