import type { ReactNode } from 'react'
import { Avatar } from './ui/avatar/Avatar'
import { Badge } from './ui/badge/Badge'
import { Text } from './ui/text/Text'

export { Modal } from './ui/modal/Modal'
export { EmptyState } from './ui/empty-state/EmptyState'
export { Spinner } from './ui/spinner/Spinner'

interface AppShellProps {
  title: string
  subtitle?: string
  role: 'trainer' | 'client' | 'admin'
  userName: string
  onLogout: () => void
  children: ReactNode
  actions?: ReactNode
}

const roleLabels: Record<AppShellProps['role'], string> = {
  trainer: 'Тренер',
  client: 'Клиент',
  admin: 'Администратор',
}

/** Каркас дашборда: шапка с брендом, пользователем и выходом + контент. */
export function AppShell({ title, subtitle, role, userName, onLogout, actions, children }: AppShellProps) {
  return (
    <div className="surface-gradient min-h-screen bg-background">
      <header className="sticky top-0 z-30 border-b border-border/70 bg-surface/80 backdrop-blur-xl">
        <div className="mx-auto flex max-w-7xl items-center gap-4 px-4 py-3 sm:px-6">
          <a href="/dashboard" className="flex items-center gap-2.5 no-underline">
            <span className="grid h-9 w-9 place-items-center rounded-lg bg-primary text-primary-foreground shadow-xs">
              <BrandMark />
            </span>
            <span className="hidden flex-col leading-tight sm:flex">
              <span className="font-display text-base font-extrabold text-foreground">Fitness AI</span>
              <Text variant="caption">платформа тренера</Text>
            </span>
          </a>

          <div className="ml-auto flex items-center gap-2 sm:gap-3">
            {actions}
            <div className="hidden items-center gap-2 rounded-full border border-border bg-surface py-1 pl-1 pr-3 sm:flex">
              <Avatar name={userName} size="sm" />
              <Text as="span" variant="body" className="text-xs font-semibold">
                {userName}
              </Text>
              <Badge tone="neutral">{roleLabels[role]}</Badge>
            </div>
            <button
              type="button"
              onClick={onLogout}
              className="rounded-lg px-2.5 py-1.5 text-sm font-medium text-danger transition hover:bg-danger-soft"
            >
              Выйти
            </button>
          </div>
        </div>
      </header>

      <div className="mx-auto max-w-7xl px-4 pb-16 pt-6 sm:px-6">
        <div className="mb-6 flex flex-col gap-1">
          <Text as="h1" variant="display-md" className="sm:text-3xl">
            {title}
          </Text>
          {subtitle ? <Text variant="body-sm" className="max-w-2xl">{subtitle}</Text> : null}
        </div>
        {children}
      </div>
    </div>
  )
}

function BrandMark() {
  return (
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round">
      <path d="M6.5 7v10M3.5 9.5v5M17.5 7v10M20.5 9.5v5M6.5 12h11" />
    </svg>
  )
}
