import React, { forwardRef, useId } from 'react'
import { cn } from '../../../lib/utils'
import { BaseSelect } from '../select/BaseSelect'
import type { SelectOption } from '../select/BaseSelect'

const controlBase =
  'w-full rounded-lg border border-border bg-surface px-3 text-sm text-foreground transition ' +
  'outline-none placeholder:text-muted-foreground/70 ' +
  'focus:border-primary focus:ring-[3px] focus:ring-primary/25 ' +
  'disabled:cursor-not-allowed disabled:opacity-60'

function FieldWrapper({
  label,
  hint,
  error,
  id,
  children,
}: {
  label?: string
  hint?: string
  error?: string
  id: string
  children: React.ReactNode
}) {
  return (
    <div className="flex w-full flex-col gap-1.5">
      {label ? (
        <label htmlFor={id} className="text-sm font-medium text-foreground">
          {label}
        </label>
      ) : null}
      {children}
      {error ? (
        <span id={`${id}-error`} role="alert" className="text-xs font-medium text-danger">
          {error}
        </span>
      ) : hint ? (
        <span id={`${id}-hint`} className="text-xs text-muted-foreground">
          {hint}
        </span>
      ) : null}
    </div>
  )
}

export interface InputProps extends Omit<React.InputHTMLAttributes<HTMLInputElement>, 'size'> {
  label?: string
  hint?: string
  error?: string
  icon?: React.ReactNode
  trailingIcon?: React.ReactNode
}

export const Input = forwardRef<HTMLInputElement, InputProps>(
  ({ label, hint, error, icon, trailingIcon, className, id, disabled, ...props }, ref) => {
    const autoId = useId()
    const inputId = id ?? autoId

    return (
      <FieldWrapper label={label} hint={hint} error={error} id={inputId}>
        <div
          className={cn(
            'flex items-center gap-2 rounded-lg border border-border bg-surface px-3 transition',
            'focus-within:border-primary focus-within:ring-[3px] focus-within:ring-primary/25',
            error && 'border-danger focus-within:ring-danger/25',
            disabled && 'cursor-not-allowed opacity-60',
            className
          )}
        >
          {icon ? (
            <span className="flex shrink-0 items-center text-muted-foreground" aria-hidden="true">
              {icon}
            </span>
          ) : null}
          <input
            ref={ref}
            id={inputId}
            disabled={disabled}
            aria-invalid={error ? true : undefined}
            className="h-10 min-w-0 flex-1 border-0 bg-transparent p-0 text-sm outline-none placeholder:text-muted-foreground/70 disabled:cursor-not-allowed"
            {...props}
          />
          {trailingIcon ? (
            <span className="flex shrink-0 items-center text-muted-foreground">{trailingIcon}</span>
          ) : null}
        </div>
      </FieldWrapper>
    )
  }
)

Input.displayName = 'Input'

export interface TextareaProps extends React.TextareaHTMLAttributes<HTMLTextAreaElement> {
  label?: string
  hint?: string
  error?: string
}

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaProps>(
  ({ label, hint, error, className, id, rows = 3, ...props }, ref) => {
    const autoId = useId()
    const fieldId = id ?? autoId
    return (
      <FieldWrapper label={label} hint={hint} error={error} id={fieldId}>
        <textarea
          ref={ref}
          id={fieldId}
          rows={rows}
          aria-invalid={error ? true : undefined}
          className={cn(controlBase, 'resize-none py-2.5', error && 'border-danger', className)}
          {...props}
        />
      </FieldWrapper>
    )
  }
)

Textarea.displayName = 'Textarea'

export interface SelectProps {
  label?: string
  hint?: string
  error?: string
  id?: string
  value?: string | number
  onChange: (event: { target: { value: string } }) => void
  children: React.ReactNode
  disabled?: boolean
  required?: boolean
  name?: string
  className?: string
  'aria-label'?: string
}

export const Select = forwardRef<HTMLButtonElement, SelectProps>(
  ({ label, hint, error, className, id, children, value, onChange, disabled, required, name, 'aria-label': ariaLabel }, ref) => {
    const autoId = useId()
    const fieldId = id ?? autoId
    const options: SelectOption[] = React.Children.toArray(children).flatMap((child) => {
      if (!React.isValidElement<{ value?: string | number; children?: React.ReactNode; disabled?: boolean }>(child) || child.type !== 'option') return []
      return [{ value: String(child.props.value ?? child.props.children ?? ''), label: child.props.children, disabled: child.props.disabled }]
    })
    return (
      <FieldWrapper label={label} hint={hint} error={error} id={fieldId}>
        <BaseSelect
          triggerRef={ref}
          id={fieldId}
          label={ariaLabel || label}
          value={String(value ?? '')}
          options={options}
          onValueChange={(next) => onChange({ target: { value: next } })}
          disabled={disabled}
          required={required}
          invalid={Boolean(error)}
          describedBy={error ? `${fieldId}-error` : hint ? `${fieldId}-hint` : undefined}
          name={name}
          className={cn(error && 'border-danger', className)}
        />
      </FieldWrapper>
    )
  }
)

Select.displayName = 'Select'
