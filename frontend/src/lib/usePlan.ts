import { useCallback, useEffect, useState } from 'react'
import { getPlanComments, getPlanDetails, getPlanVersions } from '../api'
import type { PlanComment, PlanFull, PlanVersionSummary } from '../api'

export interface PlanBundle {
  plan: PlanFull
  versions: PlanVersionSummary[]
  comments: PlanComment[]
}

/**
 * Загрузка плана со связанными данными.
 *
 * Асинхронная функция объявлена внутри эффекта: раньше `loadAll` был
 * useCallback с зависимостью от `toast`, менялся на каждом рендере и
 * перезапускал эффект — получался бесконечный цикл запросов и рендеров.
 */
export function usePlan(planId: number | null) {
  const [bundle, setBundle] = useState<PlanBundle | null>(null)
  const [isLoading, setIsLoading] = useState(planId !== null)
  const [error, setError] = useState<string | null>(
    planId === null ? 'План не найден' : null
  )

  const load = useCallback(async (): Promise<PlanBundle> => {
    if (planId === null) throw new Error('План не задан')
    const [plan, versions, comments] = await Promise.all([
      getPlanDetails(planId),
      getPlanVersions(planId).catch(() => []),
      getPlanComments(planId).catch(() => []),
    ])
    return { plan, versions, comments }
  }, [planId])

  useEffect(() => {
    if (planId === null) return
    let cancelled = false
    // Загрузка — асинхронная операция; старт в микрозадаче, чтобы не делать
    // синхронный setState внутри эффекта (лишний каскадный рендер).
    const task = window.setTimeout(() => {
      if (cancelled) return
      setIsLoading(true)
      setError(null)
      load()
        .then((data) => {
          if (!cancelled) setBundle(data)
        })
        .catch((err: unknown) => {
          if (!cancelled) {
            const failure = err as { response?: { data?: { detail?: string } } }
            setError(failure.response?.data?.detail ?? 'Не удалось загрузить план')
          }
        })
        .finally(() => {
          if (!cancelled) setIsLoading(false)
        })
    }, 0)
    return () => {
      cancelled = true
      window.clearTimeout(task)
    }
  }, [planId, load])

  const reload = useCallback(async () => {
    const data = await load()
    setBundle(data)
  }, [load])

  const setPlan = useCallback((next: PlanFull) => {
    setBundle((prev) => (prev ? { ...prev, plan: next } : prev))
  }, [])

  const setVersions = useCallback((next: PlanVersionSummary[]) => {
    setBundle((prev) => (prev ? { ...prev, versions: next } : prev))
  }, [])

  return { bundle, isLoading, error, reload, setPlan, setVersions }
}
