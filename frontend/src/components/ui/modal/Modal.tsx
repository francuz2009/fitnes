import React, { useEffect, useRef } from 'react'
import { cn } from '../../../lib/utils'
import { IconX } from '../../icons'

export interface ModalProps {
  open: boolean
  title: string
  description?: string
  onClose: () => void
  children?: React.ReactNode
  footer?: React.ReactNode
  className?: string
}

/**
 * РњРѕРґР°Р»СЊРЅРѕРµ РѕРєРЅРѕ UI-РєРёС‚Р°.
 *
 * Р”РѕСЃС‚СѓРїРЅРѕСЃС‚СЊ: role="dialog", aria-modal, Escape, Р±Р»РѕРєРёСЂРѕРІРєР° РїСЂРѕРєСЂСѓС‚РєРё,
 * РІРѕР·РІСЂР°С‚ С„РѕРєСѓСЃР° РЅР° СЌР»РµРјРµРЅС‚, РєРѕС‚РѕСЂС‹Р№ РѕС‚РєСЂС‹Р» РѕРєРЅРѕ.
 */
export function Modal({ open, title, description, onClose, children, footer, className }: ModalProps) {
  const panelRef = useRef<HTMLDivElement>(null)
  const previousFocus = useRef<HTMLElement | null>(null)

  useEffect(() => {
    if (!open) return
    previousFocus.current = document.activeElement as HTMLElement | null
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', onKey)
    document.body.style.overflow = 'hidden'
    const panel = panelRef.current
    const focusable = panel?.querySelector<HTMLElement>(
      'input, select, textarea, button, [href], [tabindex]:not([tabindex="-1"])'
    )
    focusable?.focus()

    return () => {
      window.removeEventListener('keydown', onKey)
      document.body.style.overflow = ''
      previousFocus.current?.focus?.()
    }
  }, [open, onClose])

  if (!open) return null

  return (
    <div
      className="fixed inset-0 z-50 flex items-end justify-center bg-slate-900/40 p-0 backdrop-blur-sm sm:items-center sm:p-4"
      onMouseDown={onClose}
    >
      <div
        ref={panelRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="modal-title"
        className={cn(
          'animate-pop-in w-full max-w-lg rounded-t-2xl bg-surface p-6 shadow-xl sm:rounded-2xl',
          className
        )}
        onMouseDown={(event) => event.stopPropagation()}
      >
        <div className="mb-4 flex items-start justify-between gap-4">
          <div>
            <h2 id="modal-title" className="font-display text-lg font-bold text-foreground">
              {title}
            </h2>
            {description ? <p className="mt-1 text-sm text-muted-foreground">{description}</p> : null}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Р—Р°РєСЂС‹С‚СЊ"
            className="rounded-lg p-1.5 text-muted-foreground transition hover:bg-muted hover:text-foreground"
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
