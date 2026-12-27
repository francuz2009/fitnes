import { useEffect, useState } from 'react'
import { getPlanDetails } from '../api/plans'
import type { PlanFull } from '../api/types'
import { WEEKDAYS_FULL, formatDate, statusMeta } from '../lib/plan'
import { Alert, Badge, Button, Modal, Spinner } from './ui'

function PreviewContent({ planId }: { planId: number }) {
  const [plan, setPlan] = useState<PlanFull | null>(null)
  const [error, setError] = useState(false)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let active = true
    void getPlanDetails(planId).then((result) => {
      if (active) setPlan(result)
    }).catch(() => {
      if (active) setError(true)
    })
    return () => { active = false }
  }, [planId, attempt])

  if (error) return (
    <Alert tone="danger">
      Не удалось загрузить план.{' '}
      <button type="button" className="underline" onClick={() => {
        setError(false)
        setAttempt((value) => value + 1)
      }}>Повторить</button>
    </Alert>
  )
  if (!plan) return <Spinner label="Загружаем план…" />

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
        <span>План #{plan.id} · {formatDate(plan.week_start_date)}</span>
        <Badge tone="neutral">{statusMeta(plan.status).label}</Badge>
      </div>
      {plan.plan_data.days.filter((day) => day.exercises.length > 0).map((day) => (
        <section key={day.day_of_week} className="space-y-2 rounded-xl border border-border p-3">
          <h3 className="font-semibold">{WEEKDAYS_FULL[day.day_of_week - 1] ?? day.day_of_week} · {day.focus}</h3>
          <ul className="space-y-2 text-sm">
            {day.exercises.map((exercise, index) => (
              <li key={`${exercise.exercise_variant_id}-${index}`}>
                <div className="flex flex-wrap justify-between gap-2">
                  <span>{exercise.exercise_name}</span>
                  <span className="text-muted-foreground">
                    {exercise.sets ?? '—'} × {exercise.reps ?? '—'}
                    {exercise.weight_kg != null ? ` · ${exercise.weight_kg} кг` : ''}
                  </span>
                </div>
                <p className="text-xs text-muted-foreground">
                  {exercise.intensity_note || '—'}
                  {exercise.rest_sec != null ? ` · отдых ${exercise.rest_sec} с` : ''}
                </p>
                {exercise.rationale && <p className="text-xs text-muted-foreground">{exercise.rationale}</p>}
              </li>
            ))}
          </ul>
        </section>
      ))}
      {!!plan.plan_data.warnings?.length && (
        <Alert tone="warning" title="Замечания">
          <ul className="list-disc space-y-1 pl-4">
            {plan.plan_data.warnings.map((warning, index) => <li key={index}>{warning}</li>)}
          </ul>
        </Alert>
      )}
    </div>
  )
}

export function PlanPreviewModal({ planIds, onClose, onEdit }: {
  planIds: number[]
  onClose: () => void
  onEdit: (id: number) => void
}) {
  const [selected, setSelected] = useState(planIds[0])

  return (
    <Modal open={planIds.length > 0} title="Просмотр плана" onClose={onClose}
      className="max-w-2xl"
      footer={<>
        <Button variant="outline" onClick={onClose}>Закрыть</Button>
        <Button onClick={() => onEdit(selected)}>Редактировать</Button>
      </>}>
      {planIds.length > 1 && (
        <div className="mb-4 flex flex-wrap gap-2">
          {planIds.map((id, index) => (
            <Button key={id} size="sm" variant={selected === id ? 'primary' : 'outline'}
              onClick={() => setSelected(id)}>Неделя {index + 1}</Button>
          ))}
        </div>
      )}
      <div className="max-h-[60vh] overflow-y-auto pr-1">
        <PreviewContent key={selected} planId={selected} />
      </div>
    </Modal>
  )
}
