import React from 'react'
import { cn } from '../../../lib/utils'
import { Card } from '../card/Card'

export interface EmptyStateProps extends React.HTMLAttributes<HTMLDivElement> {
  title: string
  description?: string
  icon?: React.ReactNode
  action?: React.ReactNode
}

/** Пустое состояние: объясняет, что здесь появится и что сделать. */
export const EmptyState = ({ title, description, icon, action, className, ...props }: EmptyStateProps) => (
  <Card className={cn('flex flex-col items-center gap-2 px-6 py-12 text-center', className)} {...props}>
    <span className="grid h-12 w-12 place-items-center rounded-xl bg-muted text-muted-foreground" aria-hidden="true">
      {icon ?? (
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7">
          <path d="M4.5 7.5h15v11a2 2 0 0 1-2 2h-11a2 2 0 0 1-2-2v-11ZM8 7.5V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2.5" />
        </svg>
      )}
    </span>
    <p className="font-display text-base font-bold text-foreground">{title}</p>
    {description ? <p className="max-w-sm text-sm text-muted-foreground">{description}</p> : null}
    {action ? <div className="mt-2">{action}</div> : null}
  </Card>
)
