import React from 'react'
import { cn } from '../../../lib/utils'

export interface TabItem {
  id: string
  label: string
  icon?: React.ReactNode
  count?: number
}

export interface TabsProps {
  items: TabItem[]
  value: string
  onValueChange: (value: string) => void
  variant?: 'solid' | 'underline'
  className?: string
  'aria-label'?: string
}

/** Переключатель вкладок с корректными ARIA-ролями. */
export function Tabs({ items, value, onValueChange, variant = 'solid', className, 'aria-label': label }: TabsProps) {
  return (
    <div
      role="tablist"
      aria-label={label}
      className={cn(
        variant === 'solid' ? 'inline-flex rounded-xl bg-muted p-1' : 'flex gap-1 border-b border-border',
        className
      )}
    >
      {items.map((item) => {
        const active = item.id === value
        return (
          <button
            key={item.id}
            type="button"
            role="tab"
            aria-selected={active}
            onClick={() => onValueChange(item.id)}
            className={cn(
              'inline-flex items-center gap-1.5 text-sm font-semibold transition',
              variant === 'solid'
                ? cn('rounded-lg px-4 py-2', active ? 'bg-surface text-foreground shadow-xs' : 'text-muted-foreground hover:text-foreground')
                : cn('-mb-px border-b-2 px-3 py-2', active ? 'border-primary text-primary' : 'border-transparent text-muted-foreground hover:text-foreground')
            )}
          >
            {item.icon ? <span aria-hidden="true">{item.icon}</span> : null}
            {item.label}
            {typeof item.count === 'number' ? (
              <span className="rounded-full bg-muted px-1.5 text-[11px] text-muted-foreground">{item.count}</span>
            ) : null}
          </button>
        )
      })}
    </div>
  )
}
