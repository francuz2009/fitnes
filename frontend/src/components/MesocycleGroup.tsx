import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import type { PlanSummary } from '../api'
import { IconChevronDown, IconChevronRight } from './icons'
import { formatDate, statusMeta } from '../lib/plan'
import { levelLabel } from '../lib/content'

interface Props {
  weeks: PlanSummary[]
  onOpen: (plan: PlanSummary) => void
  clientId?: number
}

export function MesocycleGroup({ weeks, onOpen }: Props) {
  const [open, setOpen] = useState(true)
  const total = weeks.length
  const done = weeks.filter((w) => w.status === 'approved').length
  const progress = total > 0 ? Math.round((done / total) * 100) : 0

  return (
    <div className="overflow-hidden rounded-xl border border-slate-200 bg-white">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center gap-3 px-4 py-3 text-left hover:bg-slate-50"
      >
        <span className="grid h-9 w-9 place-items-center rounded-xl bg-gradient-to-br from-emerald-500 to-teal-600 text-xs font-bold text-white">
          {total}
        </span>
        <span className="flex-1">
          <span className="block text-sm font-semibold text-slate-800">
            Мезоцикл · {total}{' '}
            {total === 1 ? 'неделя' : total < 5 ? 'недели' : 'недель'}
          </span>
          <span className="block text-xs text-slate-500">
            Утверждено {done} из {total}
          </span>
        </span>
        <span className="flex items-center gap-2">
          <span className="hidden sm:block h-2 w-24 overflow-hidden rounded-full bg-slate-100">
            <span
              className="block h-full bg-emerald-500 transition-all"
              style={{ width: `${progress}%` }}
            />
          </span>
          <IconChevronDown
            size={16}
            className={`text-slate-400 transition ${open ? 'rotate-180' : ''}`}
          />
        </span>
      </button>

      {open ? (
        <ul className="divide-y divide-slate-100 border-t border-slate-100">
          {weeks.map((week, i) => {
            const status = statusMeta(week.status)
            const weekNum = week.mesocycle_week ?? i + 1
            return (
              <li key={week.id}>
                <button
                  type="button"
                  onClick={() => onOpen(week)}
                  className="group flex w-full items-center gap-3 px-4 py-2.5 text-left hover:bg-slate-50"
                >
                  <span className="grid h-7 w-7 place-items-center rounded-lg bg-slate-100 text-xs font-bold text-slate-500">
                    {weekNum}
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block text-sm font-medium text-slate-800">
                      Неделя {weekNum} · {formatDate(week.week_start_date)}
                    </span>
                    <span className="block text-xs text-slate-500">
                      #{week.id} · {week.ai_model_version}
                    </span>
                  </span>
                  <span className={status.className}>{status.label}</span>
                  <IconChevronRight
                    size={14}
                    className="text-slate-300 group-hover:text-emerald-500"
                  />
                </button>
              </li>
            )
          })}
        </ul>
      ) : null}
    </div>
  )
}
