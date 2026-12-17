import type { PlanFull, PlannedExercise, PlanStatus, PlanSummary } from '../api'
export { formatDate, formatDateTime, parseServerDate } from './time'

export const WEEKDAYS = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс']

export const WEEKDAYS_FULL = [
  'Понедельник',
  'Вторник',
  'Среда',
  'Четверг',
  'Пятница',
  'Суббота',
  'Воскресенье',
]

export const focusAccent: Record<string, string> = {
  'Всё тело A': 'from-emerald-500 to-teal-600',
  'Всё тело B': 'from-sky-500 to-indigo-600',
  'Всё тело C': 'from-violet-500 to-fuchsia-600',
}

export function statusMeta(status: PlanStatus) {
  switch (status) {
    case 'approved':
      return { label: 'Утверждён', className: 'badge-approved' }
    case 'edited':
      return { label: 'Отредактирован', className: 'badge-edited' }
    default:
      return { label: 'Черновик ИИ', className: 'badge-draft' }
  }
}

export function trainingDays(plan: PlanFull | null) {
  if (!plan) return []
  return plan.plan_data.days
    .filter((day) => day.exercises.length > 0)
    .sort((a, b) => a.day_of_week - b.day_of_week)
}

export function totalSets(exercises: PlannedExercise[]) {
  return exercises.reduce((sum, exercise) => sum + (exercise.sets ?? 0), 0)
}

export function planVolume(plan: PlanFull | null) {
  const days = trainingDays(plan)
  const exercises = days.flatMap((day) => day.exercises)
  const minutes = exercises.reduce((sum, exercise) => {
    const sets = exercise.sets ?? 0
    const rest = exercise.rest_sec ?? 90
    return sum + sets * (rest + 45)
  }, 0)
  return {
    trainingDays: days.length,
    exercises: exercises.length,
    sets: totalSets(exercises),
    minutes: Math.round(minutes / 60),
  }
}

export function parseRir(note: string | null | undefined): number | null {
  const match = /RIR\s*(\d+)/i.exec(note ?? '')
  return match ? Number(match[1]) : null
}

export function parseTempo(note: string | null | undefined): string | null {
  const match = /темп\s*([0-9\-Xx]+)/i.exec(note ?? '')
  return match ? match[1] : null
}

export interface MesocycleGroup {
  mesocycleId: string | null
  weeks: PlanSummary[]
  weeksTotal: number
  weeksDone: number
}

export function groupPlansByMesocycle(plans: PlanSummary[]): MesocycleGroup[] {
  const groups = new Map<string | null, PlanSummary[]>()
  for (const plan of plans) {
    const key = plan.mesocycle_id ?? null
    if (!groups.has(key)) groups.set(key, [])
    groups.get(key)!.push(plan)
  }

  const result: MesocycleGroup[] = []
  for (const [mesocycleId, weeks] of groups) {
    weeks.sort((a, b) => a.week_start_date.localeCompare(b.week_start_date))
    const weeksDone = weeks.filter((w) => w.status === 'approved').length
    result.push({
      mesocycleId,
      weeks,
      weeksTotal: weeks.length,
      weeksDone,
    })
  }

  // Сортировка: сначала мезоциклы с более новыми неделями
  result.sort((a, b) => {
    const aDate = a.weeks[a.weeks.length - 1]?.week_start_date ?? ''
    const bDate = b.weeks[b.weeks.length - 1]?.week_start_date ?? ''
    return bDate.localeCompare(aDate)
  })

  return result
}
