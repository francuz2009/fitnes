import type { ReactNode } from 'react'
import { useEffect } from 'react'
import { IconX } from './icons'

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

export function AppShell({ title, subtitle, role, userName, onLogout, actions, children }: AppShellProps) {
  return (
    <div className="app-shell">
      <header className="sticky top-0 z-30 border-b border-slate-200/70 bg-white/80 backdrop-blur-xl">
        <div className="mx-auto flex max-w-7xl items-center gap-4 px-4 py-3 sm:px-6">
          <a href="/dashboard" className="flex items-center gap-2.5 no-underline">
            <span className="grid h-9 w-9 place-items-center rounded-xl bg-gradient-to-br from-emerald-500 to-teal-600 text-white shadow-sm">
              <BrandMark />
            </span>
            <span className="hidden flex-col leading-tight sm:flex">
              <span className="font-display text-base font-extrabold text-slate-900">Fitness AI</span>
              <span className="text-[11px] font-medium text-slate-500">платформа тренера</span>
            </span>
          </a>

          <div className="ml-auto flex items-center gap-2 sm:gap-3">
            {actions}
            <div className="hidden items-center gap-2 rounded-full border border-slate-200 bg-white py-1 pl-1 pr-3 sm:flex">
              <span className="grid h-7 w-7 place-items-center rounded-full bg-slate-100 text-xs font-bold text-slate-600">
                {initials(userName)}
              </span>
              <span className="text-xs font-semibold text-slate-700">{userName}</span>
              <span className="text-[10px] uppercase tracking-wide text-slate-400">{roleLabels[role]}</span>
            </div>
            <button type="button" onClick={onLogout} className="btn-ghost btn-sm" title="Выйти">
              Выйти
            </button>
          </div>
        </div>
      </header>

      <div className="mx-auto max-w-7xl px-4 pb-16 pt-6 sm:px-6">
        <div className="mb-6 flex flex-col gap-1">
          <h1 className="font-display text-2xl font-extrabold text-slate-900 sm:text-3xl">{title}</h1>
          {subtitle ? <p className="max-w-2xl text-sm text-slate-500">{subtitle}</p> : null}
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

function initials(name: string) {
  const parts = name.trim().split(/\s+/).filter(Boolean)
  if (parts.length === 0) return '?'
  return (parts[0][0] + (parts[1]?.[0] ?? '')).toUpperCase()
}

export function Modal({
  open,
  title,
  description,
  onClose,
  children,
  footer,
}: {
  open: boolean
  title: string
  description?: string
  onClose: () => void
  children: ReactNode
  footer?: ReactNode
}) {
  useEffect(() => {
    if (!open) return
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', onKey)
    document.body.style.overflow = 'hidden'
    return () => {
      window.removeEventListener('keydown', onKey)
      document.body.style.overflow = ''
    }
  }, [open, onClose])

  if (!open) return null

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" onMouseDown={onClose}>
      <div className="modal-panel" onMouseDown={(event) => event.stopPropagation()}>
        <div className="mb-4 flex items-start justify-between gap-4">
          <div>
            <h2 className="font-display text-lg font-bold text-slate-900">{title}</h2>
            {description ? <p className="mt-1 text-sm text-slate-500">{description}</p> : null}
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-100 hover:text-slate-600"
            aria-label="Закрыть"
          >
            <IconX size={16} />
          </button>
        </div>
        {children}
        {footer ? <div className="mt-6 flex justify-end gap-2">{footer}</div> : null}
      </div>
    </div>
  )
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string
  description?: string
  action?: ReactNode
}) {
  return (
    <div className="card flex flex-col items-center justify-center gap-2 px-6 py-12 text-center">
      <span className="grid h-12 w-12 place-items-center rounded-2xl bg-slate-100 text-slate-400">
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7">
          <path d="M4.5 7.5h15v11a2 2 0 0 1-2 2h-11a2 2 0 0 1-2-2v-11ZM8 7.5V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2.5" />
        </svg>
      </span>
      <p className="font-display text-base font-bold text-slate-800">{title}</p>
      {description ? <p className="max-w-sm text-sm text-slate-500">{description}</p> : null}
      {action ? <div className="mt-2">{action}</div> : null}
    </div>
  )
}

export function Spinner({ label }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-2 py-10 text-sm text-slate-500">
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-slate-300 border-t-emerald-600" />
      {label ?? 'Загрузка…'}
    </div>
  )
}
