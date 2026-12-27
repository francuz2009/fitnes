import { useMemo, useState } from 'react'
import { Input } from './ui'
import { IconLock } from './icons'
import { passwordStrength } from '../lib/password'

export interface PasswordPolicyInfo {
  minLength: number
  classesRequired: number
}

export interface PasswordFieldProps {
  label: string
  value: string
  onChange: (value: string) => void
  policy: PasswordPolicyInfo
  autoComplete?: 'new-password' | 'current-password'
  error?: string
  showMeter?: boolean
  placeholder?: string
  id?: string
}

/**
 * Поле пароля с переключателем видимости и индикатором сложности.
 * Требования показываем рядом, пока пользователь вводит пароль.
 */
export function PasswordField({
  label,
  value,
  onChange,
  policy,
  autoComplete = 'new-password',
  error,
  showMeter = true,
  placeholder,
  id,
}: PasswordFieldProps) {
  const [visible, setVisible] = useState(false)
  const strength = useMemo(
    () => passwordStrength(value, policy.minLength),
    [value, policy.minLength]
  )

  return (
    <div className="space-y-2">
      <Input
        id={id}
        label={label}
        type={visible ? 'text' : 'password'}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        autoComplete={autoComplete}
        placeholder={placeholder ?? `Минимум ${policy.minLength} символов`}
        required
        error={error}
        icon={<IconLock size={18} />}
        trailingIcon={
          <button
            type="button"
            onClick={() => setVisible((current) => !current)}
            aria-label={visible ? 'Скрыть пароль' : 'Показать пароль'}
            className="text-xs font-semibold text-muted-foreground hover:text-foreground"
          >
            {visible ? 'Скрыть' : 'Показать'}
          </button>
        }
      />
      {showMeter && value ? (
        <div className="space-y-1">
          <div className="flex gap-1" aria-hidden="true">
            {[1, 2, 3, 4].map((step) => (
              <span
                key={step}
                className={`h-1 flex-1 rounded-full ${
                  strength.score >= step ? strength.tone : 'bg-muted'
                }`}
              />
            ))}
          </div>
          <p className="text-xs text-muted-foreground" aria-live="polite">
            Надёжность: {strength.label} · минимум {policy.minLength} символов и{' '}
            {policy.classesRequired} вида символов (строчные, заглавные, цифры, спецсимволы)
          </p>
        </div>
      ) : null}
    </div>
  )
}
