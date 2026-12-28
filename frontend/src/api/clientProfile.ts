import api from './client'
import type { FitnessLevel, SportIntensity } from './types'

export type TrainingGoal = 'strength' | 'hypertrophy' | 'endurance' | 'health'
export const trainingGoalLabels: Record<TrainingGoal, string> = {
  strength: 'Сила', hypertrophy: 'Рост мышц', endurance: 'Выносливость', health: 'Общая форма',
}
export interface TrainingProfile {
  age: number | null
  sex: 'female' | 'male' | null
  training_goal: TrainingGoal | null
  fitness_level: FitnessLevel | null
  weekly_sessions: number | null
  additional_sport: string | null
  additional_sport_intensity: SportIntensity | null
  additional_sport_sessions: number | null
  free_text_notes: string | null
}

export async function getTrainingProfile(): Promise<TrainingProfile> {
  const { data } = await api.get<TrainingProfile>('/api/users/profile')
  return data
}

export async function updateTrainingProfile(profile: TrainingProfile): Promise<void> {
  await api.put('/api/users/profile', profile)
}
