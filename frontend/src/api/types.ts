export interface PlannedExercise {
  exercise_variant_id: number
  exercise_name: string
  sets: number | null
  reps: string | null
  intensity_note: string | null
  rationale: string
}

export interface TrainingDay {
  day_of_week: number
  focus: string
  exercises: PlannedExercise[]
}

export interface WeeklyPlanDraft {
  week_number: number
  days: TrainingDay[]
  agent_notes: string
  warnings: string[]
}

export interface PlanSummary {
  id: number
  week_start_date: string
  status: 'draft_ai' | 'edited' | 'approved'
  ai_model_version: string
  created_at: string
  approved_at: string | null
}

export interface PlanFull extends PlanSummary {
  client_id: number
  trainer_id: number
  plan_data: WeeklyPlanDraft
}

export interface Exercise {
  id: number
  name: string
  primary_muscles: string[]
  equipment: string[]
  description: string | null
  movement_pattern: string | null
  difficulty_level: string | null
  contraindications: string[]
  variant_context: Record<string, unknown>
  is_canonical: boolean
  canonical_exercise_id: number | null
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

export interface Client {
  id: number
  full_name: string
  email: string
  fitness_level: string | null
}

export interface UserProfile {
  age: number
  goal: 'strength' | 'hypertrophy' | 'endurance' | 'health'
  workout_type: 'gym' | 'home' | 'street'
  fitness_per_week: number
  additional_sports: string[]
  notes: string
}

export interface UserPayload {
  id: number
  email: string
  full_name: string
  role: string
}
