import api from './client'
import type {
  Exercise,
  WorkoutTemplate,
  TemplateExercise,
  UserProfile,
  WorkoutPlan,
  Client,
  ExerciseMedia,
  ExerciseMediaCreate,
  ExerciseMediaUpdate,
} from './types'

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

export async function getTrainerClients(): Promise<Client[]> {
  const { data } = await api.get('/api/trainer/clients')
  return data
}

export async function getTrainers() {
  const { data } = await api.get('/api/trainers')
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

export async function getExerciseMedia(
  exerciseId: number
): Promise<ExerciseMedia[]> {
  const { data } = await api.get<ExerciseMedia[]>(
    `/api/exercises/${exerciseId}/media`
  )
  return data
}

export async function createExerciseMedia(
  exerciseId: number,
  payload: ExerciseMediaCreate
): Promise<ExerciseMedia> {
  const { data } = await api.post<ExerciseMedia>(
    `/api/exercises/${exerciseId}/media`,
    payload
  )
  return data
}

export async function updateExerciseMedia(
  exerciseId: number,
  mediaId: number,
  payload: ExerciseMediaUpdate
): Promise<ExerciseMedia> {
  const { data } = await api.put<ExerciseMedia>(
    `/api/exercises/${exerciseId}/media/${mediaId}`,
    payload
  )
  return data
}

export async function deleteExerciseMedia(
  exerciseId: number,
  mediaId: number
): Promise<{ deleted: boolean }> {
  const { data } = await api.delete(
    `/api/exercises/${exerciseId}/media/${mediaId}`
  )
  return data
}

export async function setPrimaryExerciseMedia(
  exerciseId: number,
  mediaId: number
): Promise<ExerciseMedia> {
  const { data } = await api.post<ExerciseMedia>(
    `/api/exercises/${exerciseId}/media/${mediaId}/primary`
  )
  return data
}
