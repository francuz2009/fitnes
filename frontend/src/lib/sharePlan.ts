import type { PlanFull, TrainingDay } from '../api'
import { WEEKDAYS_FULL, formatDate, parseRir, totalSets } from './plan'

export type ShareChannel = 'whatsapp' | 'telegram' | 'vk' | 'sms' | 'copy'

export const MAX_MESSENGER_TEXT = 4000

export function describeExercise(exercise: TrainingDay['exercises'][number]): string {
  const parts: string[] = []
  if (exercise.sets !== null) {
    parts.push(exercise.reps ? `${exercise.sets} × ${exercise.reps}` : `${exercise.sets} подх.`)
  }
  if (typeof exercise.weight_kg === 'number') parts.push(`${exercise.weight_kg} кг`)
  const rir = parseRir(exercise.intensity_note)
  if (rir !== null) parts.push(`RIR ${rir}`)
  if (typeof exercise.rest_sec === 'number') parts.push(`отдых ${exercise.rest_sec} с`)
  return parts.join(', ')
}

function describeDay(day: TrainingDay): string {
  const exercises = day.exercises
  if (exercises.length === 0) return ''
  const weekday = WEEKDAYS_FULL[day.day_of_week - 1] ?? `День ${day.day_of_week}`
  const header = `${weekday} — ${day.focus || 'Тренировка'} (${exercises.length} упр., ${totalSets(exercises)} сетов)`
  const lines = exercises.map((exercise, index) => {
    const details = describeExercise(exercise)
    return `${index + 1}. ${exercise.exercise_name}${details ? ` — ${details}` : ''}`
  })
  return [header, ...lines].join('\n')
}

/** Текстовый список упражнений плана для отправки в мессенджер. */
export function buildPlanShareText(plan: PlanFull): string {
  const days = plan.plan_data.days
    .filter((day) => day.exercises.length > 0)
    .sort((a, b) => a.day_of_week - b.day_of_week)

  const totalExercises = days.reduce((sum, day) => sum + day.exercises.length, 0)
  const header = [
    `План тренировок на неделю от ${formatDate(plan.week_start_date)}`,
    `Тренировок: ${days.length} · Упражнений: ${totalExercises}`,
  ].join('\n')

  const dayBlocks = days.map(describeDay).filter(Boolean)
  const result = dayBlocks.length > 0 ? `${header}\n\n${dayBlocks.join('\n\n')}` : header
  return normalizeShareText(result)
}

/** Ссылки на шаринг для мессенджеров; null — канал не поддерживает предзаполнение текста. */
export function buildShareLink(channel: ShareChannel, text: string, pageUrl?: string): string | null {
  const encodedText = encodeURIComponent(text)
  switch (channel) {
    case 'whatsapp':
      return `https://wa.me/?text=${encodedText}`
    case 'telegram': {
      const url = pageUrl ? `&url=${encodeURIComponent(pageUrl)}` : ''
      return `https://t.me/share/url?text=${encodedText}${url}`
    }
    case 'vk':
      return `https://vk.com/share.php?comment=${encodedText}`
    case 'sms':
      return `sms:?body=${encodedText}`
    default:
      return null
  }
}

export const SHARE_CHANNELS: readonly {
  id: Exclude<ShareChannel, 'copy'>
  label: string
  hint: string
}[] = [
  { id: 'whatsapp', label: 'WhatsApp', hint: 'Откроется чат с текстом плана' },
  { id: 'telegram', label: 'Telegram', hint: 'Выберите чат в Telegram' },
  { id: 'vk', label: 'ВКонтакте', hint: 'Текст станет комментарием к записи' },
  { id: 'sms', label: 'SMS', hint: 'Откроется приложение сообщений' },
]

/**
 * Возвращает текст, но не больше лимита мессенджера, и признак обрезки.
 * Блоки дней отбрасываются полностью, чтобы не оставлять рваные строки.
 */
export function fitShareText(text: string, limit = MAX_MESSENGER_TEXT): { text: string; truncated: boolean } {
  if (text.length <= limit) return { text, truncated: false }
  const notice = '\n\n…список обрезан'
  const blocks = text.split('\n\n')
  const kept: string[] = []
  for (const block of blocks) {
    const candidate = [...kept, block].join('\n\n')
    if (candidate.length + notice.length > limit) break
    kept.push(block)
  }
  const result = kept.length > 0 ? `${kept.join('\n\n')}${notice}` : `…список обрезан до ${limit} символов`
  return { text: result, truncated: true }
}

/** Нормализует «45 с» / « 45  с » / «—» для удобочитаемости в мессенджерах. */
export function normalizeShareText(text: string): string {
  return text
    .replace(/[ \t\u00a0]+/g, ' ')
    .replace(/ *\n */g, '\n')
    .replace(/\n{3,}/g, '\n\n')
    .trim()
}
