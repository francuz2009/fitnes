import { useEffect, useState } from 'react'
import { createPlanReview, getPlanReviews } from '../api/trainingTools'
import type { PlanReview, ReviewEdits } from '../api/trainingTools'
import { Alert, Button, Card, Select, Spinner } from './ui'

const editLabels: Record<ReviewEdits, string> = {
  none: 'Без правок',
  minor: 'Небольшие правки',
  major: 'Существенные правки',
}

export function PlanReviews({ planId }: { planId: number }) {
  return <ReviewContent key={planId} planId={planId} />
}

function ReviewContent({ planId }: { planId: number }) {
  const [reviews, setReviews] = useState<PlanReview[]>([])
  const [rating, setRating] = useState(5)
  const [edits, setEdits] = useState<ReviewEdits>('none')
  const [notes, setNotes] = useState('')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [saved, setSaved] = useState(false)
  const [reload, setReload] = useState(0)

  useEffect(() => {
    let cancelled = false
    getPlanReviews(planId).then((items) => {
      if (!cancelled) setReviews(items)
    }).catch(() => {
      if (!cancelled) setError('Не удалось загрузить отзывы')
    }).finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [planId, reload])

  const save = async () => {
    setSaving(true)
    setError('')
    setSaved(false)
    try {
      const review = await createPlanReview(planId, { rating, edits, notes: notes.trim() })
      setReviews((previous) => [review, ...previous])
      setNotes('')
      setSaved(true)
    } catch {
      setError('Не удалось сохранить отзыв')
    } finally {
      setSaving(false)
    }
  }

  return (
    <Card className="space-y-3 p-4">
      <h2 className="font-semibold">Оценка плана тренером</h2>
      {error && <Alert tone="danger">{error} <button type="button" className="underline" onClick={() => {
        setError('')
        setLoading(true)
        setReload((value) => value + 1)
      }}>Обновить</button></Alert>}
      {saved && <Alert tone="success">Отзыв сохранён</Alert>}
      <form className="space-y-3" onSubmit={(event) => { event.preventDefault(); void save() }}>
        <label className="flex flex-col gap-1 text-sm">Оценка
          <Select aria-label="Оценка" value={rating} onChange={(event) => setRating(Number(event.target.value))}>
            {[1, 2, 3, 4, 5].map((value) => <option key={value} value={value}>{value} / 5</option>)}
          </Select>
        </label>
        <label className="flex flex-col gap-1 text-sm">Объём правок
          <Select aria-label="Правки" value={edits} onChange={(event) => setEdits(event.target.value as ReviewEdits)}>
            {Object.entries(editLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </Select>
        </label>
        <label className="flex flex-col gap-1 text-sm">Комментарий
          <textarea className="rounded-lg border border-border bg-surface p-2" maxLength={2000} value={notes} onChange={(event) => setNotes(event.target.value)} />
        </label>
        <Button type="submit" loading={saving}>Сохранить отзыв</Button>
      </form>
      {loading && <Spinner label="Загружаем отзывы…" />}
      {reviews.map((review) => <div key={review.id} className="border-t border-border pt-2 text-sm">
        <p>{review.rating}/5 · {editLabels[review.edits]}</p>
        {review.notes && <p className="text-muted-foreground">{review.notes}</p>}
      </div>)}
    </Card>
  )
}
