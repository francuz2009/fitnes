import api from './client'
import type {
  AuditLogEntry,
  ExerciseAddRequest,
  ExerciseReplaceRequest,
  ExerciseUpdateRequest,
  GeneratePlanRequest,
  GeneratePlanResponse,
  PlanComment,
  PlanCommentCreate,
  PlanFull,
  PlanPeriod,
  PlanSummary,
  PlanVersionDetail,
  PlanVersionSummary,
  RegenerateDayRequest,
  RevertResponse,
  TaskStatus,
  WeeklyPlanDraft,
} from './types'

export async function generatePlan(
  request: GeneratePlanRequest
): Promise<GeneratePlanResponse> {
  const { data } = await api.post<GeneratePlanResponse>(
    '/api/plans/generate',
    request
  )
  return data
}

export async function triggerPlanGeneration(
  clientId: number,
  weeklySessions?: number
): Promise<GeneratePlanResponse> {
  return generatePlan({
    client_id: clientId,
    period: 'week',
    weekly_sessions: weeklySessions,
  })
}

export async function checkTaskStatus(taskId: string): Promise<TaskStatus> {
  const { data } = await api.get<TaskStatus>(`/api/plans/tasks/${taskId}`)
  return data
}

export async function getPlansForClient(
  clientId: number
): Promise<PlanSummary[]> {
  const { data } = await api.get<PlanSummary[]>(
    `/api/trainer/clients/${clientId}/plans`
  )
  return data
}

/**
 * Утверждённые планы текущего клиента.
 * Клиентский дашборд должен использовать именно этот эндпоинт:
 * тренерский /api/trainer/clients/{id}/plans для клиента отвечает 403.
 */
export async function getMyPlans(): Promise<PlanSummary[]> {
  const { data } = await api.get<PlanSummary[]>('/api/plans/my')
  return data
}

export async function getPlanDetails(planId: number): Promise<PlanFull> {
  const { data } = await api.get<PlanFull>(`/api/plans/${planId}`)
  return data
}

export async function updatePlan(
  planId: number,
  planData: WeeklyPlanDraft
): Promise<{ message: string; status: string }> {
  const { data } = await api.put(`/api/plans/${planId}`, planData)
  return data
}

export async function approvePlan(planId: number): Promise<{
  message: string
  plan_id: number
  status: string
  diff_stats: Record<string, unknown> | null
}> {
  const { data } = await api.post(`/api/plans/${planId}/approve`)
  return data
}

export async function updateExercise(
  planId: number,
  dayIndex: number,
  exIndex: number,
  patch: ExerciseUpdateRequest
): Promise<WeeklyPlanDraft> {
  const { data } = await api.patch<WeeklyPlanDraft>(
    `/api/plans/${planId}/days/${dayIndex}/exercises/${exIndex}`,
    patch
  )
  return data
}

export async function deleteExercise(
  planId: number,
  dayIndex: number,
  exIndex: number
): Promise<WeeklyPlanDraft> {
  const { data } = await api.delete<WeeklyPlanDraft>(
    `/api/plans/${planId}/days/${dayIndex}/exercises/${exIndex}`
  )
  return data
}

export async function replaceExercise(
  planId: number,
  dayIndex: number,
  exIndex: number,
  payload: ExerciseReplaceRequest
): Promise<WeeklyPlanDraft> {
  const { data } = await api.post<WeeklyPlanDraft>(
    `/api/plans/${planId}/days/${dayIndex}/exercises/${exIndex}/replace`,
    payload
  )
  return data
}

export async function addExercise(
  planId: number,
  dayIndex: number,
  payload: ExerciseAddRequest
): Promise<WeeklyPlanDraft> {
  const { data } = await api.post<WeeklyPlanDraft>(
    `/api/plans/${planId}/days/${dayIndex}/exercises`,
    payload
  )
  return data
}

export async function getPlanComments(planId: number): Promise<PlanComment[]> {
  const { data } = await api.get<PlanComment[]>(`/api/plans/${planId}/comments`)
  return data
}

export async function postPlanComment(
  planId: number,
  payload: PlanCommentCreate
): Promise<PlanComment> {
  const { data } = await api.post<PlanComment>(
    `/api/plans/${planId}/comments`,
    payload
  )
  return data
}

export async function getPlanVersions(
  planId: number
): Promise<PlanVersionSummary[]> {
  const { data } = await api.get<PlanVersionSummary[]>(
    `/api/plans/${planId}/versions`
  )
  return data
}

export async function getPlanVersion(
  planId: number,
  versionId: number
): Promise<PlanVersionDetail> {
  const { data } = await api.get<PlanVersionDetail>(
    `/api/plans/${planId}/versions/${versionId}`
  )
  return data
}

export async function revertPlanToVersion(
  planId: number,
  versionId: number
): Promise<RevertResponse> {
  const { data } = await api.post<RevertResponse>(
    `/api/plans/${planId}/revert/${versionId}`
  )
  return data
}

export async function getPlanAuditLog(
  planId: number
): Promise<AuditLogEntry[]> {
  const { data } = await api.get<AuditLogEntry[]>(
    `/api/plans/${planId}/audit-log`
  )
  return data
}

export async function regenerateDay(
  planId: number,
  dayIndex: number,
  feedback: string | null
): Promise<WeeklyPlanDraft> {
  const { data } = await api.post<WeeklyPlanDraft>(
    `/api/plans/${planId}/days/${dayIndex}/regenerate`,
    { feedback } as RegenerateDayRequest
  )
  return data
}

export type { PlanPeriod }

export async function deletePlan(planId: number): Promise<void> {
  await api.delete(`/api/plans/${planId}`)
}
