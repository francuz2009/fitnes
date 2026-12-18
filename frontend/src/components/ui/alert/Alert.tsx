import React from 'react'
import { cn } from '../../../lib/utils'
import { IconAlert, IconCheck, IconInfo } from '../../icons'

export type AlertTone = 'info' | 'success' | 'warning' | 'danger' | 'error'

const tones: Record<AlertTone, { box: string; icon: string; Icon: typeof IconInfo }> = {
  info: { box: 'border-info/25 bg-info-soft text-info', icon: 'text-info', Icon: IconInfo },
  success: { box: 'border-success/25 bg-success-soft text-success', icon: 'text-success', Icon: IconCheck },
  warning: { box: 'border-warning/25 bg-warning-soft text-warning', icon: 'text-warning', Icon: IconAlert },
  danger: { box: 'border-danger/25 bg-danger-soft text-danger', icon: 'text-danger', Icon: IconAlert },
  error: { box: 'border-danger/25 bg-danger-soft text-danger', icon: 'text-danger', Icon: IconAlert },
}

export interface AlertProps extends React.HTMLAttributes<HTMLDivElement> {
  tone?: AlertTone
  title?: string
}

/** Встроенное сообщение: ошибка формы, предупреждения правил, успех. */
export const Alert = ({ tone = 'info', title, className, children, ...props }: AlertProps) => {
  const config = tones[tone]
  const Icon = config.Icon
  return (
    <div role={tone === 'danger' ? 'alert' : 'status'} className={cn('rounded-xl border px-4 py-3', config.box, className)} {...props}>
      <div className="flex items-start gap-2">
        <Icon size={16} className={cn('mt-0.5 shrink-0', config.icon)} />
        <div className="min-w-0 flex-1 text-sm">
          {title ? <p className="mb-1 font-semibold">{title}</p> : null}
          {children ? <div className="space-y-1 leading-relaxed">{children}</div> : null}
        </div>
      </div>
    </div>
  )
}
