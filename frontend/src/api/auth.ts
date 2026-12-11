import api from './client'
import type { UserPayload } from './types'

export async function login(
  email: string,
  password: string
): Promise<UserPayload> {
  const { data } = await api.post('/api/auth/login', { email, password })
  localStorage.setItem('access_token', data.access_token)
  localStorage.setItem('user', JSON.stringify(data.user))
  return data.user
}

export async function register(
  email: string,
  password: string,
  full_name: string,
  role: string,
  trainer_id: number | null = null
): Promise<UserPayload> {
  const { data } = await api.post('/api/auth/register', {
    email,
    password,
    full_name,
    role,
    trainer_id,
  })
  localStorage.setItem('access_token', data.access_token)
  localStorage.setItem('user', JSON.stringify(data.user))
  return data.user
}

export function logout() {
  localStorage.removeItem('access_token')
  localStorage.removeItem('user')
}

export function getCurrentUser(): UserPayload | null {
  const userStr = localStorage.getItem('user')
  return userStr ? JSON.parse(userStr) : null
}
