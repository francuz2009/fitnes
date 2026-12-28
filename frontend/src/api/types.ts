export interface UserPayload {
  id: number
  email: string
  full_name: string
  role: 'admin' | 'trainer' | 'client'
  email_verified?: boolean
  must_change_password?: boolean
}

/** Карточка тренера в публичном списке — намеренно без email. */
export interface TrainerOption {
  id: number
  full_name: string
}

export type FitnessLevel = 'beginner' | 'intermediate' | 'advanced'
export type SportIntensity = 'low' | 'moderate' | 'high'

export interface Client {
  id: number
  full_name: string
  email: string
  fitness_level: FitnessLevel | null
  age?: number | null
  sex?: 'female' | 'male' | null
  training_goal?: 'strength' | 'hypertrophy' | 'endurance' | 'health' | null
  weekly_sessions?: number | null
  free_text_notes?: string | null
  extracted_limitations?: string[]
  additional_sport?: string | null
  additional_sport_intensity?: SportIntensity | null
  additional_sport_sessions?: number | null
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

export type MediaType = 'image' | 'video_link' | 'gif'

export interface ExerciseMedia {
  id: number
  exercise_id: number
  media_type: MediaType
  url: string
  poster_url: string | null
  caption: string | null
  is_primary: boolean
  updated_at: string
}

export interface ExerciseMediaCreate {
  media_type: MediaType
  url: string
  poster_url?: string | null
  caption?: string | null
  is_primary?: boolean
}

export interface ExerciseMediaUpdate {
  media_type?: MediaType
  url?: string
  poster_url?: string | null
  caption?: string | null
  is_primary?: boolean
}

export interface PlannedExercise {
  exercise_variant_id: number
  exercise_name: string
  sets: number | null
  reps: string | null
  rest_sec?: number | null
  intensity_note: string | null
  rationale: string
  weight_kg?: number | null
}

export interface TrainingDay {
  day_of_week: number
  focus: string
  exercises: PlannedExercise[]
}

export interface CompletedDayInfo {
  session_id: string
  performed_at: string
  exercise_count: number
  day_of_week?: number | null
  focus?: string | null
}

export interface WeeklyPlanDraft {
  week_number: number
  days: TrainingDay[]
  agent_notes: string
  warnings: string[]
  quality_report?: {
    checks: { code: string; passed: boolean; detail: string }[]
    exercise_count: number
    training_days: number
  } | null
  completed_days?: Record<string, CompletedDayInfo>
}

export type PlanStatus = 'draft_ai' | 'edited' | 'approved'

export interface PlanSummary {
  id: number
  week_start_date: string
  status: PlanStatus
  ai_model_version: string
  created_at: string
  approved_at: string | null
  mesocycle_id?: string | null
  mesocycle_week?: number | null
  phase?: string | null
}

export interface PlanFull extends PlanSummary {
  client_id: number
  trainer_id: number
  plan_data: WeeklyPlanDraft
}

export type PlanPeriod = 'single' | 'week' | 'month'

export interface GeneratePlanRequest {
  client_id: number
  period: PlanPeriod
  focus?: string
  exercise_count?: number
  duration_minutes?: number
  weekly_sessions?: number
}

export interface GeneratePlanResponse {
  task_id: string
  period: PlanPeriod
  status: 'processing'
  message: string
}

export interface TaskStatus {
  status: 'processing' | 'completed' | 'failed'
  progress?: string | null
  plan_id?: number
  plan_ids?: number[]
  period?: PlanPeriod
  error?: string
}

export interface ExerciseUpdateRequest {
  sets?: number | null
  reps?: string | null
  rest_sec?: number | null
  intensity_note?: string | null
  weight_kg?: number | null
  rationale?: string | null
}

export interface ExerciseReplaceRequest {
  new_variant_id: number
  reason?: string
}

export interface ExerciseAddRequest {
  exercise_variant_id: number
  sets?: number
  reps?: string
  rest_sec?: number | null
  intensity_note?: string | null
  weight_kg?: number | null
  rationale?: string
}

export interface PlanComment {
  id: number
  plan_id: number
  exercise_variant_id: number | null
  day_index: number | null
  author_role: 'client' | 'trainer'
  author_id: number
  author_name: string
  comment_text: string
  created_at: string
}

export interface PlanCommentCreate {
  comment_text: string
  exercise_variant_id?: number | null
  day_index?: number | null
}

export type ChangeSource =
  | 'generated'
  | 'edited'
  | 'approved'
  | 'reverted'
  | 'backfill'

export interface PlanVersionSummary {
  id: number
  plan_id: number
  version_number: number
  status_snapshot: PlanStatus
  change_source: ChangeSource
  changed_by_user_id: number | null
  changed_by_name: string | null
  reason: string | null
  created_at: string
}

export interface PlanVersionDetail extends PlanVersionSummary {
  plan_data: WeeklyPlanDraft
}

export interface RevertResponse {
  message: string
  plan_id: number
  new_version_id: number
  new_version_number: number
  reverted_to_version_number: number
}

export interface AuditLogEntry {
  id: number
  model_version: string
  prompt_version: string
  prompt_hash: string
  initiated_by_user_id: number | null
  initiated_by_name: string | null
  retrieved_exercise_ids: number[]
  warnings: string[]
  diff_stats: Record<string, unknown> | null
  created_at: string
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

export interface TemplateExercise {
  exercise_id: number
  sets: number
  reps: string
  rest_sec: number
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

export interface UserProfile {
  age: number
  goal: 'strength' | 'hypertrophy' | 'endurance' | 'health'
  workout_type: 'gym' | 'home' | 'street'
  fitness_per_week: number
  additional_sports: string[]
  notes: string
}

export interface WorkoutLogEntry {
  exercise_variant_id: number
  sets_done?: number | null
  reps_done?: string | null
  weight_kg?: number | null
  notes?: string | null
}

export interface WorkoutLogRequest {
  plan_id: number
  day_index: number
  entries: WorkoutLogEntry[]
}

export interface WorkoutLogResponse {
  session_id: string
  saved: number
  plan_id: number
  day_index: number
  message: string
}

export interface WorkoutSessionSummary {
  session_id: string
  performed_at: string | null
  exercise_count: number
}

export interface RegenerateDayRequest {
  feedback?: string | null
}
