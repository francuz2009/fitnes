import React from 'react'
import { cn } from '../../../lib/utils'

export type TextVariant =
  | 'display-lg'
  | 'display-md'
  | 'display-sm'
  | 'heading'
  | 'body'
  | 'body-sm'
  | 'caption'
  | 'mono'

const variants: Record<TextVariant, string> = {
  'display-lg': 'font-display text-3xl font-extrabold tracking-[-0.02em] text-foreground',
  'display-md': 'font-display text-2xl font-extrabold tracking-[-0.02em] text-foreground',
  'display-sm': 'font-display text-xl font-bold text-foreground',
  heading: 'font-display text-base font-bold text-foreground',
  body: 'text-sm text-foreground',
  'body-sm': 'text-[13px] leading-relaxed text-muted-foreground',
  caption: 'text-xs font-medium text-muted-foreground',
  mono: 'font-mono text-xs tabular-nums text-foreground',
}

export interface TextProps extends React.HTMLAttributes<HTMLElement> {
  variant?: TextVariant
  as?: React.ElementType
}

/** Типографика UI-кита: один компонент на все текстовые стили. */
export const Text = React.memo(
  ({ className, variant = 'body', as: Tag = 'p', ...props }: TextProps) => (
    <Tag className={cn(variants[variant], className)} {...props} />
  )
)

Text.displayName = 'Text'
