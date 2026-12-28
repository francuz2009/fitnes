import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Text } from './ui'

export interface AuthLayoutProps {
  title: string
  description?: string
  children: ReactNode
}

/**
 * Общий каркас для экранов вне основной панели: подтверждение почты,
 * сброс пароля, приглашение тренера. Один вид на все служебные экраны.
 */
export function AuthLayout({ title, description, children }: AuthLayoutProps) {
  return (
    <div className="surface-gradient flex min-h-[100dvh] items-center justify-center bg-background px-3 py-5 sm:px-6 sm:py-10">
      <div className="w-full min-w-0 max-w-md rounded-2xl border border-border bg-surface p-4 shadow-xl sm:p-8">
        <Link to="/" className="mb-6 inline-flex items-center gap-2.5 no-underline" aria-label="Fitness AI — главная">
          <span className="grid h-9 w-9 place-items-center rounded-lg bg-primary text-primary-foreground shadow-xs">
            <svg
              width="20"
              height="20"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2.2"
              strokeLinecap="round"
              aria-hidden="true"
            >
              <path d="M6.5 7v10M3.5 9.5v5M17.5 7v10M20.5 9.5v5M6.5 12h11" />
            </svg>
          </span>
          <Text as="span" variant="display-sm" className="text-lg">
            Fitness AI
          </Text>
        </Link>

        <Text as="h1" variant="display-sm" className="text-xl">
          {title}
        </Text>
        {description ? (
          <Text variant="body-sm" className="mt-1.5">
            {description}
          </Text>
        ) : null}

        <div className="mt-6">{children}</div>
      </div>
    </div>
  )
}
