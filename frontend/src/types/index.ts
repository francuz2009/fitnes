export interface UserProfile {
  age: number
  goal: 'strength' | 'hypertrophy' | 'endurance' | 'health'
  workout_type: 'gym' | 'home' | 'street'
  fitness_per_week: number
  additional_sports: string[]
  notes: string
}

export interface WorkoutItem {
  exercise_id: number
  name: string
  sets: number
  reps: string
  rest_sec: number
  coach_note: string
}

export interface WorkoutPlan {
  title: string
  summary: string
  intensity: 'low' | 'medium' | 'high'
  items: WorkoutItem[]
}
