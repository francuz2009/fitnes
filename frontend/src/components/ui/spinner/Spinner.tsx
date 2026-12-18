import { cn } from '../../../lib/utils'

export interface SpinnerProps {
  label?: string
  className?: string
  size?: 'sm' | 'md'
}

/** Индикатор загрузки с подписью и ролью status для скринридеров. */
export const Spinner = ({ label = 'Загрузка…', className, size = 'md' }: SpinnerProps) => (
  <div role="status" className={cn('flex items-center justify-center gap-2 py-10 text-sm text-muted-foreground', className)}>
    <span
      className={cn(
        'animate-spin rounded-full border-2 border-border border-t-primary',
        size === 'sm' ? 'h-3.5 w-3.5' : 'h-4 w-4'
      )}
      aria-hidden="true"
    />
    {label}
  </div>
)
