import api from './client'

export interface HistoryEntry {
  exercise_variant_id: number
  exercise_name: string
  sets_done: number | null
  reps_done: string | null
  weight_kg: number | null
  notes: string | null
}
export interface HistorySession {
  session_id: string
  performed_at: string | null
  entries: HistoryEntry[]
}
export interface HistoryPage {
  sessions: HistorySession[]
  has_more: boolean
}
export interface ProgressPoint {
  performed_at: string | null
  weight_kg: number | null
  sets_done: number | null
  reps_done: string | null
}
export interface ProgressSeries {
  exercise_variant_id: number
  exercise_name: string
  points: ProgressPoint[]
}
export interface TrainingTemplate {
  id: number
  name: string
  description: string
  source_plan_id: number | null
  created_at: string
  weeks_count: number
}
export type ReviewEdits = 'none' | 'minor' | 'major'
export interface ReviewSummary {
  reviewed_plans: number
  average_rating: number | null
  minor_share: number | null
}

export async function getReviewSummary(): Promise<ReviewSummary> {
  const { data } = await api.get<ReviewSummary>('/api/training-tools/reviews/summary')
  return data
}

export interface PlanReview {
  id: number
  plan_id: number
  trainer_id: number
  rating: number
  edits: ReviewEdits
  notes: string | null
  created_at: string
}

export async function getTrainingHistory(clientId?: number, offset = 0): Promise<HistoryPage> {
  const { data } = await api.get<HistoryPage>('/api/training-tools/history', {
    params: { client_id: clientId, limit: 50, offset },
  })
  return data
}
export async function getTrainingProgress(clientId?: number): Promise<{ series: ProgressSeries[] }> {
  const { data } = await api.get<{ series: ProgressSeries[] }>('/api/training-tools/progress', {
    params: { client_id: clientId },
  })
  return data
}
export async function getTrainingTemplates(): Promise<TrainingTemplate[]> {
  const { data } = await api.get<TrainingTemplate[]>('/api/training-tools/templates')
  return data
}
export async function createTrainingTemplate(input: {
  plan_id: number
  name: string
  description: string
  include_mesocycle?: boolean
}): Promise<TrainingTemplate> {
  const { data } = await api.post<TrainingTemplate>('/api/training-tools/templates', input)
  return data
}
export async function deleteTrainingTemplate(id: number): Promise<void> {
  await api.delete(`/api/training-tools/templates/${id}`)
}
export async function applyTrainingTemplate(id: number, input: {
  client_id: number
  week_start_date: string
}): Promise<{ plan_id: number; plan_ids?: number[] }> {
  const { data } = await api.post<{ plan_id: number; plan_ids?: number[] }>(`/api/training-tools/templates/${id}/apply`, input)
  return data
}
export async function getPlanReviews(planId: number): Promise<PlanReview[]> {
  const { data } = await api.get<PlanReview[]>(`/api/training-tools/plans/${planId}/reviews`)
  return data
}
export async function createPlanReview(planId: number, input: {
  rating: number
  edits: ReviewEdits
  notes: string
}): Promise<PlanReview> {
  const { data } = await api.post<PlanReview>(`/api/training-tools/plans/${planId}/reviews`, input)
  return data
}
