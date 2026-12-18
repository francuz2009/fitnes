import React from 'react'
import { cn } from '../../../lib/utils'

export interface ProgressProps extends React.HTMLAttributes<HTMLDivElement> {
  value: number
  max?: number
  label?: string
}

/** Полоса прогресса (например, утверждено недель мезоцикла). */
export const Progress = ({ value, max = 100, label, className, ...props }: ProgressProps) => {
  const percent = max <= 0 ? 0 : Math.min(100, Math.round((value / max) * 100))
  return (
    <div
      role="progressbar"
      aria-valuenow={value}
      aria-valuemin={0}
      aria-valuemax={max}
      aria-label={label}
      className={cn('h-2 w-full overflow-hidden rounded-full bg-muted', className)}
      {...props}
    >
      <span className="block h-full rounded-full bg-primary transition-all" style={{ width: `${percent}%` }} />
    </div>
  )
}
