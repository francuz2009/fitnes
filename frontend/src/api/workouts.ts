import api from './client'
import type {
  WorkoutLogRequest,
  WorkoutLogResponse,
  WorkoutSessionSummary,
} from './types'

export async function logClientWorkout(
  payload: WorkoutLogRequest
): Promise<WorkoutLogResponse> {
  const { data } = await api.post<WorkoutLogResponse>(
    '/api/workouts/log',
    payload
  )
  return data
}

export async function getMySessions(
  limit = 20
): Promise<WorkoutSessionSummary[]> {
  const { data } = await api.get<WorkoutSessionSummary[]>(
    '/api/workouts/sessions',
    {
      params: { limit },
    }
  )
  return data
}
