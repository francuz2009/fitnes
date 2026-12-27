'use client'

import React, { forwardRef } from 'react'
import { cva, type VariantProps } from 'class-variance-authority'
import { cn } from '../../../lib/utils'

const buttonVariants = cva(
  [
    'inline-flex min-w-0 max-w-full items-center justify-center gap-2 whitespace-normal rounded-lg border border-transparent text-center',
    'font-semibold shadow-xs transition-colors select-none no-underline',
    'focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-primary/25',
    'disabled:pointer-events-none disabled:cursor-not-allowed disabled:opacity-50',
  ],
  {
    variants: {
      variant: {
        primary: 'bg-primary text-primary-foreground hover:bg-primary-hover',
        secondary: 'bg-primary-soft text-primary hover:bg-emerald-100',
        outline: 'border-border bg-surface text-foreground hover:bg-muted',
        ghost: 'text-primary hover:bg-primary-soft shadow-none',
        danger: 'bg-danger text-danger-foreground hover:bg-rose-700',
        'danger-ghost': 'text-danger hover:bg-danger-soft shadow-none',
      },
      size: {
        sm: 'min-h-[32px] px-3.5 py-1 text-[13px]',
        md: 'min-h-[40px] px-4 py-2 text-sm',
        lg: 'min-h-[44px] px-5 py-2 text-base',
        xl: 'min-h-[48px] px-6 py-2 text-base',
      },
      iconOnly: {
        true: 'px-0 aspect-square',
        false: '',
      },
    },
    defaultVariants: {
      variant: 'primary',
      size: 'md',
      iconOnly: false,
    },
  }
)

type ButtonVariantProps = VariantProps<typeof buttonVariants>

export interface ButtonProps
  extends ButtonVariantProps,
    Omit<React.ButtonHTMLAttributes<HTMLButtonElement>, 'color'> {
  /** Если задан — кнопка рендерится ссылкой */
  href?: string
  loading?: boolean
  dot?: boolean
  leadingIcon?: React.ReactNode
  trailingIcon?: React.ReactNode
  block?: boolean
  target?: string
  rel?: string
}

export const Button = forwardRef<HTMLButtonElement | HTMLAnchorElement, ButtonProps>(
  (allProps, ref) => {
    const {
      variant = 'primary',
      size = 'md',
      iconOnly = false,
      block = false,
      loading = false,
      dot = false,
      leadingIcon,
      trailingIcon,
      disabled,
      className,
      children,
      ...props
    } = allProps

    const isDisabled = Boolean(disabled) || loading
    const classes = cn(buttonVariants({ variant, size, iconOnly }), block && 'w-full', className)

    const inner = (
      <>
        {loading ? (
          <span
            className="h-4 w-4 animate-spin rounded-full border-2 border-current border-r-transparent"
            aria-hidden="true"
          />
        ) : null}
        {!loading && dot ? <span className="h-2 w-2 rounded-full bg-current" aria-hidden="true" /> : null}
        {!loading && leadingIcon ? (
          <span className="inline-flex shrink-0 items-center [&_svg]:size-4" aria-hidden="true">
            {leadingIcon}
          </span>
        ) : null}
        {children}
        {!loading && trailingIcon ? (
          <span className="inline-flex shrink-0 items-center [&_svg]:size-4" aria-hidden="true">
            {trailingIcon}
          </span>
        ) : null}
      </>
    )

    if (typeof props.href === 'string') {
      const { href, ...anchorProps } = props as React.AnchorHTMLAttributes<HTMLAnchorElement> & {
        href: string
      }
      return (
        <a
          ref={ref as React.Ref<HTMLAnchorElement>}
          href={href}
          className={classes}
          aria-disabled={isDisabled}
          data-disabled={isDisabled || undefined}
          {...anchorProps}
        >
          {inner}
        </a>
      )
    }

    const buttonProps = props as React.ButtonHTMLAttributes<HTMLButtonElement>
    return (
      <button
        ref={ref as React.Ref<HTMLButtonElement>}
        type="button"
        className={classes}
        {...buttonProps}
        disabled={isDisabled}
        data-disabled={isDisabled || undefined}
        aria-busy={loading || undefined}
      >
        {inner}
      </button>
    )
  }
)

Button.displayName = 'Button'
