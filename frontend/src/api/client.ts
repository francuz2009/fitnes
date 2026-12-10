// src/api/client.ts
import axios from 'axios'

const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

const api = axios.create({
  baseURL: API_URL,
})

// Автоматически добавляем токен ко всем запросам
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// ==========================================
// 1. АВТОРИЗАЦИЯ
// ==========================================

export async function login(email: string, password: string) {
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
) {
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

export function getCurrentUser() {
  const userStr = localStorage.getItem('user')
  return userStr ? JSON.parse(userStr) : null
}

// ==========================================
// 2. ТИПЫ ДАННЫХ
// ==========================================

export interface Exercise {
  id: number
  name: string
  muscle_group: string
  equipment: string
  description: string
  tags: string[]
}

export interface TemplateExercise {
  exercise_id: number
  sets: number
  reps: string
  rest_sec: number
  notes: string
}

export interface WorkoutTemplate {
  id: number
  name: string
  description: string
  target_intensity: string
  exercises: TemplateExercise[]
  is_ai_generated: boolean
  created_at: string
}

export interface UserProfile {
  age: number
  goal: 'strength' | 'hypertrophy' | 'endurance' | 'health'
  workout_type: 'gym' | 'home' | 'street'
  fitness_per_week: number
  additional_sports: string[]
  notes: string
}

export interface WorkoutPlan {
  title: string
  summary: string
  intensity: 'low' | 'medium' | 'high'
  items: {
    exercise_id: number
    name: string
    sets: number
    reps: string
    rest_sec: number
    coach_note: string
  }[]
}

// ==========================================
// 3. API ЗАПРОСЫ
// ==========================================

export async function getExercises(): Promise<Exercise[]> {
  const { data } = await api.get('/api/exercises')
  return data
}

export async function createExercise(exercise: Omit<Exercise, 'id'>) {
  const { data } = await api.post('/api/exercises', exercise)
  return data
}

export async function createTemplate(template: {
  name: string
  description: string
  target_intensity: string
  exercises: TemplateExercise[]
  is_ai_generated: boolean
}): Promise<WorkoutTemplate> {
  const { data } = await api.post('/api/trainer/templates', template)
  return data
}

export async function getTemplates(): Promise<WorkoutTemplate[]> {
  const { data } = await api.get('/api/trainer/templates')
  return data
}

export async function generateWorkout(
  profile: UserProfile
): Promise<WorkoutPlan> {
  const { data } = await api.post<WorkoutPlan>(
    '/api/workouts/generate',
    profile
  )
  return data
}

export interface Client {
  id: number
  full_name: string
  email: string
  fitness_level: string | null
}

export async function getTrainerClients(): Promise<Client[]> {
  const { data } = await api.get('/api/trainer/clients')
  return data
}

export async function assignWorkout(
  client_id: number,
  template_id: number,
  scheduled_date: string
) {
  const { data } = await api.post('/api/trainer/assign', {
    client_id,
    template_id,
    scheduled_date,
  })
  return data
}

export async function getTrainers() {
  const { data } = await api.get('/api/trainers')
  return data
}

export async function getAllClients() {
  const { data } = await api.get('/api/admin/clients')
  return data
}

export async function reassignClient(clientId: number, newTrainerId: number) {
  const { data } = await api.put(
    `/api/admin/clients/${clientId}/reassign`,
    null,
    {
      params: { new_trainer_id: newTrainerId },
    }
  )
  return data
}

export async function deleteClient(clientId: number) {
  const { data } = await api.delete(`/api/admin/clients/${clientId}`)
  return data
}
