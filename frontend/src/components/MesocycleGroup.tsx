import { useState } from 'react'
import type { PlanSummary } from '../api'
import { Badge, Button, Card, Progress, Text } from './ui'
import { IconChevronDown, IconChevronRight } from './icons'
import { formatDate, statusMeta } from '../lib/plan'

interface Props {
  weeks: PlanSummary[]
  onOpen: (plan: PlanSummary) => void
  onDelete?: (plan: PlanSummary) => void
  clientId?: number
}

const statusTone: Record<string, 'neutral' | 'primary' | 'success'> = {
  'Черновик ИИ': 'neutral',
  Отредактирован: 'primary',
  Утверждён: 'success',
}

function isNewPlan(createdAt: string): boolean {
  const hasTimezone = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(createdAt)
  const timestamp = Date.parse(hasTimezone ? createdAt : `${createdAt}Z`)
  const age = Date.now() - timestamp
  return Number.isFinite(timestamp) && age >= 0 && age < 24 * 60 * 60 * 1000
}

/** Группа недель одного мезоцикла: сворачиваемый список с прогрессом. */
export function MesocycleGroup({ weeks, onOpen, onDelete }: Props) {
  const [open, setOpen] = useState(true)
  const total = weeks.length
  const done = weeks.filter((w) => w.status === 'approved').length

  return (
    <Card className="overflow-hidden">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        className="flex w-full min-w-0 flex-wrap items-center gap-3 px-3 py-3 text-left transition hover:bg-muted/50 sm:px-4"
      >
        <span className="grid h-9 w-9 place-items-center rounded-lg bg-primary text-xs font-bold text-primary-foreground">
          {total}
        </span>
        <span className="flex-1">
          <Text variant="body" className="font-semibold">
            Мезоцикл · {total} {total === 1 ? 'неделя' : total < 5 ? 'недели' : 'недель'}
          </Text>
          <Text variant="caption">
            Утверждено {done} из {total}
          </Text>
        </span>
        <span className="flex items-center gap-2">
          <Progress value={done} max={total} className="hidden w-24 sm:block" label="Утверждено недель" />
          <IconChevronDown
            size={16}
            className={`text-muted-foreground transition ${open ? 'rotate-180' : ''}`}
          />
        </span>
      </button>

      {open ? (
        <ul className="divide-y divide-border/60 border-t border-border/60">
          {weeks.map((week, i) => {
            const status = statusMeta(week.status)
            const weekNum = week.mesocycle_week ?? i + 1
            return (
              <li key={week.id} className="flex items-center">
                <button
                  type="button"
                  onClick={() => onOpen(week)}
                  className="group flex min-w-0 flex-1 items-center gap-3 px-4 py-2.5 text-left transition hover:bg-muted/50"
                >
                  <span className="grid h-7 w-7 place-items-center rounded-md bg-muted text-xs font-bold text-muted-foreground">
                    {weekNum}
                  </span>
                  <span className="min-w-0 flex-1">
                    <Text variant="body" className="block font-medium">
                      Неделя {weekNum} · {formatDate(week.week_start_date)}
                    </Text>
                    <Text variant="caption" className="block">
                      #{week.id} · {week.ai_model_version}
                    </Text>
                  </span>
                  {isNewPlan(week.created_at) && <Badge tone="primary">Новый</Badge>}
                  <Badge tone={statusTone[status.label] ?? 'neutral'}>{status.label}</Badge>
                  <IconChevronRight
                    size={14}
                    className="text-muted-foreground/60 transition group-hover:text-primary"
                  />
                </button>
                {onDelete && (
                  <button
                    type="button"
                    className="mr-3 rounded-lg px-2 py-1 text-sm text-danger hover:bg-danger-soft"
                    aria-label={`Удалить план #${week.id}`}
                    onClick={() => onDelete(week)}
                  >
                    Удалить
                  </button>
                )}
              </li>
            )
          })}
        </ul>
      ) : null}
    </Card>
  )
}

export { Button }
