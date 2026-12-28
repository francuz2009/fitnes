import { Card, Progress, Text } from './ui'

interface ProgressCardProps {
  completed: number
  total: number
  title?: string
}

export function ProgressCard({ completed, total, title = 'Прогресс тренировок' }: ProgressCardProps) {
  const max = Math.max(1, total)
  const value = Math.max(0, Math.min(completed, total))

  return (
    <Card className="space-y-3 p-4 sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Text as="h2" variant="heading">{title}</Text>
        <Text variant="mono">{value} / {total}</Text>
      </div>
      <Progress value={value} max={max} label={title} />
      {total === 0 ? <Text variant="caption">Пока нет запланированных тренировок</Text> : null}
    </Card>
  )
}
