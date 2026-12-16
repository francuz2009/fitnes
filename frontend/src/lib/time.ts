/**
 * Разбор дат с сервера.
 *
 * Бэкенд хранит время без зоны и отдаёт ISO-строки вида
 * "2027-01-04T21:59:35.473789" (без суффикса "Z"). `new Date(...)` в браузере
 * трактует такие строки как локальное время, но между движками это поведение
 * не гарантировано — поэтому разбираем вручную.
 */
export function parseServerDate(value: string | null | undefined): Date | null {
  if (!value) return null
  const normalized = value.trim().replace(' ', 'T')
  const withZone = /(Z|[+-]\d{2}:?\d{2})$/i.test(normalized) ? normalized : `${normalized}Z`
  const date = new Date(withZone)
  return Number.isNaN(date.getTime()) ? null : date
}

export function formatDate(value: string | null | undefined): string {
  const date = parseServerDate(value)
  if (!date) return '—'
  return date.toLocaleDateString('ru-RU', { day: '2-digit', month: 'short', year: 'numeric' })
}

export function formatDateTime(value: string | null | undefined): string {
  const date = parseServerDate(value)
  if (!date) return '—'
  return date.toLocaleString('ru-RU', {
    day: '2-digit',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  })
}
