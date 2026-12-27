import { useEffect, useId, useLayoutEffect, useRef, useState } from 'react'
import type { KeyboardEvent, ReactNode, Ref } from 'react'
import { createPortal } from 'react-dom'
import { cn } from '../../../lib/utils'
import { IconCheck, IconChevronDown } from '../../icons'
import { Modal } from '../modal/Modal'

export interface SelectOption {
  value: string
  label: ReactNode
  disabled?: boolean
}

interface BaseSelectProps {
  options: SelectOption[]
  value: string
  onValueChange: (value: string) => void
  label?: string
  id?: string
  disabled?: boolean
  required?: boolean
  invalid?: boolean
  describedBy?: string
  name?: string
  className?: string
  triggerRef?: Ref<HTMLButtonElement>
}

export function BaseSelect({
  options, value, onValueChange, label, id, disabled, required, invalid, describedBy, name, className, triggerRef,
}: BaseSelectProps) {
  const generatedId = useId()
  const listId = `${generatedId}-list`
  const buttonRef = useRef<HTMLButtonElement | null>(null)
  const popupRef = useRef<HTMLDivElement>(null)
  const [mode, setMode] = useState<'desktop' | 'mobile' | null>(null)
  const [active, setActive] = useState(0)
  const [query, setQuery] = useState('')
  const [position, setPosition] = useState({ top: 0, left: 0, width: 0, maxHeight: 240, upwards: false })
  const selected = options.find((option) => option.value === value)

  const setButton = (element: HTMLButtonElement | null) => {
    buttonRef.current = element
    if (typeof triggerRef === 'function') triggerRef(element)
    else if (triggerRef) triggerRef.current = element
  }

  const open = () => {
    if (disabled) return
    const index = options.findIndex((option) => option.value === value && !option.disabled)
    setActive(index >= 0 ? index : Math.max(0, options.findIndex((option) => !option.disabled)))
    setQuery('')
    setMode(window.matchMedia('(max-width: 639px)').matches ? 'mobile' : 'desktop')
  }
  const choose = (option: SelectOption) => {
    if (option.disabled) return
    onValueChange(option.value)
    setMode(null)
    buttonRef.current?.focus()
  }

  useEffect(() => {
    if (!mode) return
    const media = window.matchMedia('(max-width: 639px)')
    const update = () => setMode(media.matches ? 'mobile' : 'desktop')
    media.addEventListener('change', update)
    return () => media.removeEventListener('change', update)
  }, [mode])

  useLayoutEffect(() => {
    if (mode !== 'desktop') return
    const update = () => {
      const rect = buttonRef.current?.getBoundingClientRect()
      if (!rect) return
      const below = window.innerHeight - rect.bottom - 12
      const above = rect.top - 12
      const upwards = below < 180 && above > below
      const height = Math.max(80, Math.min(320, upwards ? above : below))
      const width = Math.min(rect.width, window.innerWidth - 16)
      setPosition({
        top: upwards ? rect.top - 4 : rect.bottom + 4,
        left: Math.max(8, Math.min(rect.left, window.innerWidth - width - 8)),
        width, maxHeight: height, upwards,
      })
    }
    update()
    window.addEventListener('resize', update)
    window.addEventListener('scroll', update, true)
    const outside = (event: PointerEvent) => {
      const target = event.target as Node
      if (!buttonRef.current?.contains(target) && !popupRef.current?.contains(target)) setMode(null)
    }
    document.addEventListener('pointerdown', outside)
    return () => {
      window.removeEventListener('resize', update)
      window.removeEventListener('scroll', update, true)
      document.removeEventListener('pointerdown', outside)
    }
  }, [mode])

  useEffect(() => {
    if (mode !== 'desktop') return
    const popup = popupRef.current
    const option = popup?.querySelector<HTMLElement>(`[data-index="${active}"]`)
    if (!popup || !option) return
    if (option.offsetTop < popup.scrollTop) popup.scrollTop = option.offsetTop
    else if (option.offsetTop + option.offsetHeight > popup.scrollTop + popup.clientHeight) {
      popup.scrollTop = option.offsetTop + option.offsetHeight - popup.clientHeight
    }
  }, [active, mode])

  const onKeyDown = (event: KeyboardEvent<HTMLButtonElement>) => {
    if (event.key === 'Escape' && mode) {
      event.preventDefault()
      event.stopPropagation()
      setMode(null)
      return
    }
    if (event.key === 'Tab') {
      setMode(null)
      return
    }
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault()
      if (mode === 'desktop' && options[active]) choose(options[active])
      else if (!mode) open()
      return
    }
    if (mode === 'desktop' && (event.key === 'Home' || event.key === 'End')) {
      event.preventDefault()
      const indices = options.map((_, index) => index).filter((index) => !options[index].disabled)
      const index = event.key === 'Home' ? indices[0] : indices.at(-1)
      if (index !== undefined) setActive(index)
      return
    }
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault()
      if (!mode) { open(); return }
      const step = event.key === 'ArrowDown' ? 1 : -1
      for (let offset = 1; offset <= options.length; offset++) {
        const index = (active + step * offset + options.length * 2) % options.length
        if (!options[index].disabled) { setActive(index); break }
      }
    }
  }

  const optionButton = (option: SelectOption, index: number, mobile = false) => (
    <button
      key={option.value}
      id={`${listId}-${index}`}
      data-index={index}
      type="button"
      role="option"
      aria-selected={option.value === value}
      disabled={option.disabled}
      tabIndex={mobile ? 0 : -1}
      onMouseDown={(event) => { if (!mobile) event.preventDefault() }}
      onMouseMove={() => { if (!mobile) setActive(index) }}
      onClick={() => choose(option)}
      className={cn(
        'flex w-full items-center justify-between gap-3 rounded-lg px-3 text-left text-sm text-foreground',
        mobile ? 'min-h-[48px] py-3' : 'min-h-[40px] py-2',
        (option.value === value || (!mobile && active === index)) && 'bg-primary-soft',
        'disabled:cursor-not-allowed disabled:opacity-50'
      )}
    >
      <span className="min-w-0 break-words">{option.label}</span>
      {option.value === value && <IconCheck size={18} />}
    </button>
  )

  return (
    <>
      <button
        ref={setButton}
        id={id}
        type="button"
        role="combobox"
        aria-label={label}
        aria-expanded={mode !== null}
        aria-haspopup={mode === 'mobile' ? 'dialog' : 'listbox'}
        aria-controls={mode === 'desktop' ? listId : undefined}
        aria-activedescendant={mode === 'desktop' ? `${listId}-${active}` : undefined}
        aria-required={required}
        aria-invalid={invalid || undefined}
        aria-describedby={describedBy}
        disabled={disabled}
        onClick={() => { if (mode) setMode(null); else open() }}
        onKeyDown={onKeyDown}
        className={cn(
          'flex min-h-[44px] w-full items-center justify-between gap-3 rounded-lg border border-border bg-surface px-3 text-left text-sm text-foreground',
          'transition hover:border-primary/60 focus-visible:border-primary disabled:cursor-not-allowed disabled:opacity-60',
          mode && 'border-primary ring-2 ring-primary/20', className
        )}
      >
        <span className="min-w-0 truncate">{selected?.label ?? 'Выберите вариант'}</span>
        <span className="shrink-0 text-muted-foreground"><IconChevronDown size={18} /></span>
      </button>
      {name && <input type="hidden" name={name} value={value} disabled={disabled} />}
      {required && !disabled && (
        <input type="text" required value={value} onChange={() => {}} tabIndex={-1}
          aria-hidden="true" className="sr-only"
          onInvalid={(event) => { event.preventDefault(); buttonRef.current?.focus() }} />
      )}
      {mode === 'desktop' && createPortal(
        <div ref={popupRef} id={listId} role="listbox" aria-label={label}
          style={{ position: 'fixed', top: position.top, left: position.left, width: position.width,
            maxHeight: position.maxHeight, transform: position.upwards ? 'translateY(-100%)' : undefined }}
          className="z-[70] overflow-y-auto overscroll-contain rounded-xl border border-border bg-surface p-1 shadow-xl">
          {options.map((option, index) => optionButton(option, index))}
        </div>,
        document.body
      )}
      <Modal open={mode === 'mobile'} title={label || 'Выберите вариант'} onClose={() => setMode(null)}>
        {options.length > 8 && (
          <input type="search" value={query} onChange={(event) => setQuery(event.target.value)}
            placeholder="Поиск" aria-label="Поиск вариантов"
            className="mb-3 min-h-[44px] w-full rounded-lg border border-border bg-surface px-3 text-sm" />
        )}
        <div role="listbox" aria-label={label} className="space-y-1">
          {options.map((option, index) => {
            const text = typeof option.label === 'string' || typeof option.label === 'number' ? String(option.label) : ''
            return text.toLocaleLowerCase().includes(query.toLocaleLowerCase()) ? optionButton(option, index, true) : null
          })}
        </div>
      </Modal>
    </>
  )
}
