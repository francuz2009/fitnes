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
      aria-orientation="horizontal"
      onKeyDown={(event) => {
        const buttons = Array.from(event.currentTarget.querySelectorAll<HTMLButtonElement>('[role="tab"]'))
        const current = buttons.indexOf(event.target as HTMLButtonElement)
        if (current < 0 || !buttons.length) return
        let next: number
        switch (event.key) {
          case 'ArrowRight': next = (current + 1) % buttons.length; break
          case 'ArrowLeft': next = (current - 1 + buttons.length) % buttons.length; break
          case 'Home': next = 0; break
          case 'End': next = buttons.length - 1; break
          default: return
        }
        const item = items[next]
        if (!item) return
        event.preventDefault()
        buttons[next]?.focus()
        onValueChange(item.id)
      }}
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
            tabIndex={active || (!items.some((entry) => entry.id === value) && item === items[0]) ? 0 : -1}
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
