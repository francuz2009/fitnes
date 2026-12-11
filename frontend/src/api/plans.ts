import api from './client'
import type { PlanSummary, PlanFull, WeeklyPlanDraft } from './types'

export async function getPlansForClient(
  clientId: number
): Promise<PlanSummary[]> {
  const { data } = await api.get(`/api/trainer/clients/${clientId}/plans`)
  return data
}

export async function getPlanDetails(planId: number): Promise<PlanFull> {
  const { data } = await api.get(`/api/plans/${planId}`)
  return data
}

export async function approvePlan(planId: number) {
  const { data } = await api.post(`/api/trainer/plans/${planId}/approve`)
  return data
}

export async function triggerPlanGeneration(
  clientId: number
): Promise<{ task_id: string }> {
  const { data } = await api.post(
    `/api/plans/generate_draft?client_id=${clientId}`
  )
  return data
}

export async function checkTaskStatus(taskId: string): Promise<{
  status: string
  progress?: string
  plan_id?: number
  error?: string
}> {
  const { data } = await api.get(`/api/plans/tasks/${taskId}`)
  return data
}

export async function updatePlan(planId: number, planData: WeeklyPlanDraft) {
  const { data } = await api.put(`/api/plans/${planId}`, planData)
  return data
}
