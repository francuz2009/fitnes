import React from 'react'
import { cn } from '../../../lib/utils'

type CardVariant = 'default' | 'muted' | 'elevated'

interface CardProps extends React.HTMLAttributes<HTMLDivElement> {
  variant?: CardVariant
  interactive?: boolean
}

const variants: Record<CardVariant, string> = {
  default: 'bg-surface border border-border shadow-xs',
  muted: 'bg-muted/60 border border-border/70',
  elevated: 'bg-surface border border-border shadow-md',
}

/** Карточка-контейнер UI-кита. */
export const Card = React.memo(
  ({ className, variant = 'default', interactive = false, ...props }: CardProps) => (
    <div
      className={cn(
        'rounded-xl transition-colors',
        variants[variant],
        interactive && 'hover:border-primary/40 hover:shadow-md',
        className
      )}
      {...props}
    />
  )
)

Card.displayName = 'Card'

export const CardHeader = ({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) => (
  <div className={cn('flex flex-col gap-1', className)} {...props} />
)

export const CardTitle = ({ className, ...props }: React.HTMLAttributes<HTMLHeadingElement>) => (
  <h3 className={cn('font-display text-base font-bold text-foreground', className)} {...props} />
)

export const CardDescription = ({ className, ...props }: React.HTMLAttributes<HTMLParagraphElement>) => (
  <p className={cn('text-sm text-muted-foreground', className)} {...props} />
)

export const CardContent = ({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) => (
  <div className={className} {...props} />
)

export const CardFooter = ({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) => (
  <div className={cn('flex items-center gap-2', className)} {...props} />
)
