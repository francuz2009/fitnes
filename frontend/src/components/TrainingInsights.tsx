import { useEffect, useState } from 'react'
import { getTrainingHistory, getTrainingProgress } from '../api/trainingTools'
import type { HistorySession, ProgressSeries } from '../api/trainingTools'
import { Alert, Button, Card, Select, Spinner } from './ui'

function displayDate(value: string | null): string {
  if (!value) return 'Дата неизвестна'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? 'Дата неизвестна' : date.toLocaleDateString('ru-RU')
}

function WeightChart({ series }: { series: ProgressSeries }) {
  const points = series.points
    .filter((point): point is typeof point & { weight_kg: number; performed_at: string } =>
      point.weight_kg !== null && Number.isFinite(point.weight_kg) &&
      point.performed_at !== null && Number.isFinite(Date.parse(point.performed_at)))
    .sort((a, b) => (a.performed_at ?? '').localeCompare(b.performed_at ?? ''))
  if (!points.length) return <p className="text-sm text-muted-foreground">Нет записанных весов.</p>
  const min = Math.min(...points.map((point) => point.weight_kg))
  const max = Math.max(...points.map((point) => point.weight_kg))
  const firstTime = Date.parse(points[0].performed_at)
  const lastTime = Date.parse(points[points.length - 1].performed_at)
  const coords = points.map((point) => ({
    x: firstTime === lastTime ? 180 : 32 + (Date.parse(point.performed_at) - firstTime) * 296 / (lastTime - firstTime),
    y: max === min ? 70 : 112 - (point.weight_kg - min) * 84 / (max - min),
  }))
  return (
    <div className="space-y-2">
      <svg viewBox="0 0 360 140" role="img" aria-label={`Динамика веса: от ${min} до ${max} кг`} className="w-full max-w-xl text-primary">
        <path d="M32 20 V112 H328" fill="none" stroke="currentColor" opacity=".35" />
        <polyline points={coords.map(({ x, y }) => `${x},${y}`).join(' ')} fill="none" stroke="currentColor" strokeWidth="2" />
        {coords.map(({ x, y }, index) => (
          <circle key={`${x}-${y}-${index}`} cx={x} cy={y} r="3" fill="currentColor">
            <title>{displayDate(points[index].performed_at)} · {points[index].weight_kg} кг</title>
          </circle>
        ))}
        <text x="32" y="133" fontSize="10" fill="currentColor">{displayDate(points[0].performed_at)}</text>
        <text x="328" y="133" textAnchor="end" fontSize="10" fill="currentColor">{displayDate(points[points.length - 1].performed_at)}</text>
      </svg>
      <details className="text-sm">
        <summary className="cursor-pointer">Значения графика</summary>
        <ul className="mt-2 space-y-1">
          {points.map((point, index) => (
            <li key={`${point.performed_at}-${index}`}>{displayDate(point.performed_at)} · {point.weight_kg} кг</li>
          ))}
        </ul>
      </details>
    </div>
  )
}

function InsightsContent({ clientId }: { clientId?: number }) {
  const [sessions, setSessions] = useState<HistorySession[]>([])
  const [series, setSeries] = useState<ProgressSeries[]>([])
  const [selected, setSelected] = useState<number | null>(null)
  const [hasMore, setHasMore] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [retry, setRetry] = useState(0)

  useEffect(() => {
    let cancelled = false
    Promise.all([getTrainingHistory(clientId), getTrainingProgress(clientId)])
      .then(([history, progress]) => {
        if (cancelled) return
        setSessions(history.sessions)
        setHasMore(history.has_more)
        setSeries(progress.series)
        setSelected(progress.series[0]?.exercise_variant_id ?? null)
      })
      .catch(() => { if (!cancelled) setError('Не удалось загрузить историю и прогресс') })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [clientId, retry])

  const loadMore = async () => {
    setLoading(true)
    setError('')
    try {
      const page = await getTrainingHistory(clientId, sessions.length)
      setSessions((previous) => [...previous, ...page.sessions])
      setHasMore(page.has_more)
    } catch {
      setError('Не удалось загрузить следующую страницу')
    } finally {
      setLoading(false)
    }
  }

  const current = series.find((item) => item.exercise_variant_id === selected)
  return (
    <div className="space-y-4">
      {error && <Alert tone="danger">{error} <button type="button" className="underline" onClick={() => {
        setError('')
        setLoading(true)
        setRetry((value) => value + 1)
      }}>Повторить</button></Alert>}
      {loading && <Spinner label="Загружаем данные тренировок…" />}
      <Card className="space-y-3 p-4">
        <h2 className="font-semibold">Прогресс по упражнениям</h2>
        {!loading && !series.length && <p className="text-sm text-muted-foreground">Пока нет данных о прогрессе.</p>}
        {series.length > 0 && <>
          <label className="flex flex-col gap-1 text-sm">
            Упражнение
            <Select aria-label="Упражнение" value={selected ?? ''} onChange={(event) => setSelected(Number(event.target.value))}>
              {series.map((item) => <option key={item.exercise_variant_id} value={item.exercise_variant_id}>{item.exercise_name}</option>)}
            </Select>
          </label>
          {current && <WeightChart series={current} />}
        </>}
      </Card>
      <Card className="space-y-3 p-4">
        <h2 className="font-semibold">История тренировок</h2>
        {!loading && !sessions.length && <p className="text-sm text-muted-foreground">Записанных тренировок пока нет.</p>}
        {sessions.map((session) => <details key={session.session_id} className="rounded-lg border border-border p-3">
          <summary className="cursor-pointer text-sm font-medium">{displayDate(session.performed_at)} · {session.entries.length} упражнений</summary>
          <ul className="mt-2 space-y-2 text-sm">
            {session.entries.map((entry, index) => <li key={`${entry.exercise_variant_id}-${index}`}>
              {entry.exercise_name} · {entry.sets_done ?? '—'} подходов · {entry.reps_done ?? '—'} повторов · {entry.weight_kg ?? '—'} кг
              {entry.notes && <p className="text-muted-foreground">{entry.notes}</p>}
            </li>)}
          </ul>
        </details>)}
        {hasMore && <Button variant="outline" loading={loading} onClick={loadMore}>Показать ещё</Button>}
      </Card>
    </div>
  )
}

export function TrainingInsights({ clientId }: { clientId?: number }) {
  return <InsightsContent key={clientId ?? 'self'} clientId={clientId} />
}
