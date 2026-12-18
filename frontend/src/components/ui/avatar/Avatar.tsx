import { cn } from '../../../lib/utils'

export interface AvatarProps {
  name: string
  size?: 'sm' | 'md' | 'lg'
  tone?: 'primary' | 'neutral'
  className?: string
}

function initials(name: string) {
  const parts = name.trim().split(/\s+/).filter(Boolean)
  if (parts.length === 0) return '?'
  return (parts[0][0] + (parts[1]?.[0] ?? '')).toUpperCase()
}

/** Аватар с инициалами — без загрузки внешних изображений. */
export const Avatar = ({ name, size = 'md', tone = 'primary', className }: AvatarProps) => (
  <span
    aria-hidden="true"
    className={cn(
      'grid shrink-0 place-items-center rounded-full font-bold',
      size === 'sm' && 'h-7 w-7 text-[11px]',
      size === 'md' && 'h-10 w-10 text-sm',
      size === 'lg' && 'h-11 w-11 text-base',
      tone === 'primary' ? 'bg-primary-soft text-primary' : 'bg-muted text-muted-foreground',
      className
    )}
  >
    {initials(name)}
  </span>
)
