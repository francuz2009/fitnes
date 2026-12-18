import { type ClassValue, clsx } from 'clsx'
import { twMerge } from 'tailwind-merge'

/** Склейка классов с разрешением конфликтов Tailwind (последний побеждает). */
export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}
