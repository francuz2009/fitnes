export interface PasswordStrength {
  score: number
  label: string
  tone: string
}

const CLASS_PATTERNS = [/[A-Z]|[А-ЯЁ]/, /[a-z]|[а-яё]/, /[0-9]/, /[^A-Za-zА-Яа-яЁё0-9\s]/]

/** Оценка 0–4 — подсказка для пользователя; решение принимает сервер. */
export function passwordStrength(password: string, minLength: number): PasswordStrength {
  if (!password) return { score: 0, label: '', tone: 'bg-muted' }

  const classes = CLASS_PATTERNS.filter((pattern) => pattern.test(password)).length

  let score = 0
  if (password.length >= minLength) score += 1
  if (password.length >= 12) score += 1
  if (classes >= 3) score += 1
  if (classes === 4 && password.length >= 14) score += 1

  const table: PasswordStrength[] = [
    { score: 0, label: 'Очень слабый', tone: 'bg-danger' },
    { score: 1, label: 'Слабый', tone: 'bg-danger' },
    { score: 2, label: 'Средний', tone: 'bg-warning' },
    { score: 3, label: 'Хороший', tone: 'bg-success' },
    { score: 4, label: 'Надёжный', tone: 'bg-success' },
  ]
  return table[score]
}
