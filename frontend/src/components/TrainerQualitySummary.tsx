import { useEffect, useState } from 'react'
import { getReviewSummary, type ReviewSummary } from '../api/trainingTools'

export function TrainerQualitySummary() {
  const [summary, setSummary] = useState<ReviewSummary | null>(null)
  const [error, setError] = useState(false)

  useEffect(() => {
    let active = true
    void getReviewSummary().then((result) => {
      if (active) setSummary(result)
    }).catch(() => {
      if (active) setError(true)
    })
    return () => { active = false }
  }, [])

  if (error) return <p className="text-sm text-danger">Не удалось загрузить оценки планов.</p>
  if (!summary) return <p className="text-sm text-muted-foreground">Загружаем оценки…</p>
  if (!summary.reviewed_plans) return <p className="text-sm text-muted-foreground">Оценок пока нет. Оставьте отзыв в редакторе плана.</p>
  return (
    <div className="grid gap-2 text-sm sm:grid-cols-3">
      <p>Проверено планов · <strong>{summary.reviewed_plans}</strong></p>
      <p>Средняя оценка · <strong>{summary.average_rating?.toFixed(1)} / 5</strong></p>
      <p>Без крупных правок · <strong>{Math.round((summary.minor_share ?? 0) * 100)}%</strong></p>
    </div>
  )
}
