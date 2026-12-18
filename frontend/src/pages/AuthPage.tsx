import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { login, register, getTrainers, getCurrentUser } from '../api'
import { Alert, Button, Input, Select, Text } from '../components/ui'
import {
  IconSparkles,
  IconTrending,
  IconUsers,
  IconMail,
  IconLock,
  IconUser,
} from '../components/icons'

type Mode = 'login' | 'register'
type Trainer = { id: number; full_name: string }

const highlights = [
  {
    Icon: IconSparkles,
    title: 'План за 60 секунд',
    text: 'AI-черновик по профилю, уровню и ограничениям клиента.',
  },
  {
    Icon: IconTrending,
    title: 'Программа на 4 недели',
    text: 'Мезоцикл с прогрессией: RIR, темп, объём по неделям.',
  },
  {
    Icon: IconUsers,
    title: 'Контроль тренера',
    text: 'Правки, версии и утверждение — ответственность остаётся за вами.',
  },
]

export default function AuthPage() {
  const navigate = useNavigate()
  const [mode, setMode] = useState<Mode>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [fullName, setFullName] = useState('')
  const [role, setRole] = useState<'trainer' | 'client'>('trainer')
  const [trainerId, setTrainerId] = useState<number | null>(null)
  const [trainers, setTrainers] = useState<Trainer[]>([])
  const [error, setError] = useState('')
  const [isLoading, setIsLoading] = useState(false)

  useEffect(() => {
    if (getCurrentUser()) navigate('/dashboard', { replace: true })
  }, [navigate])

  useEffect(() => {
    if (mode !== 'register') return
    getTrainers()
      .then((list) => setTrainers(list as Trainer[]))
      .catch(() => setTrainers([]))
  }, [mode])

  const submit = async (event: React.FormEvent) => {
    event.preventDefault()
    setError('')
    setIsLoading(true)
    try {
      if (mode === 'login') {
        await login(email, password)
      } else {
        if (role === 'client' && !trainerId) {
          setError('Выберите тренера из списка')
          setIsLoading(false)
          return
        }
        await register(email, password, fullName, role, trainerId)
      }
      navigate('/dashboard', { replace: true })
    } catch (err: unknown) {
      const apiError = err as { response?: { data?: { detail?: string } } }
      setError(apiError.response?.data?.detail ?? 'Не удалось выполнить вход. Проверьте данные.')
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <div className="surface-gradient flex min-h-screen items-center justify-center bg-background px-4 py-10">
      <div className="grid w-full max-w-5xl overflow-hidden rounded-2xl border border-border bg-surface shadow-xl lg:grid-cols-[1.1fr_1fr]">
        <aside className="relative hidden flex-col justify-between gap-8 bg-gradient-to-br from-emerald-600 via-teal-700 to-slate-800 p-10 text-white lg:flex">
          <div>
            <BrandLogo />
            <Text as="h1" variant="display-md" className="mt-10 leading-tight text-white">
              Персональные тренировочные планы с контролем тренера
            </Text>
            <Text as="p" variant="body-sm" className="mt-3 max-w-sm text-white/80">
              ИИ предлагает — база упражнений ограничивает — тренер утверждает, а система учится на
              каждом решении.
            </Text>
          </div>
          <ul className="space-y-4">
            {highlights.map(({ Icon, title, text }) => (
              <li key={title} className="flex gap-3">
                <span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-white/15">
                  <Icon size={18} />
                </span>
                <div>
                  <Text as="p" variant="body" className="font-semibold text-white">
                    {title}
                  </Text>
                  <Text as="p" variant="caption" className="text-white/70">
                    {text}
                  </Text>
                </div>
              </li>
            ))}
          </ul>
        </aside>

        <section className="p-6 sm:p-10">
          <div className="mb-8 flex lg:hidden">
            <BrandLogo dark />
          </div>

          <div className="mb-6 inline-flex rounded-xl bg-muted p-1">
            {(['login', 'register'] as Mode[]).map((item) => (
              <button
                key={item}
                type="button"
                onClick={() => {
                  setMode(item)
                  setError('')
                }}
                aria-pressed={mode === item}
                className={`rounded-lg px-4 py-1.5 text-sm font-semibold transition ${
                  mode === item ? 'bg-surface text-foreground shadow-xs' : 'text-muted-foreground hover:text-foreground'
                }`}
              >
                {item === 'login' ? 'Вход' : 'Регистрация'}
              </button>
            ))}
          </div>

          <Text as="h2" variant="display-md">
            {mode === 'login' ? 'С возвращением' : 'Создайте аккаунт'}
          </Text>
          <Text variant="body-sm" className="mt-1">
            {mode === 'login'
              ? 'Войдите, чтобы продолжить работу с планами.'
              : 'Пилотный доступ: 5 тренеров и 30 клиентов.'}
          </Text>

          {error ? (
            <div className="mt-5">
              <Alert tone="danger">{error}</Alert>
            </div>
          ) : null}

          <form onSubmit={submit} className="mt-6 space-y-5">
            {mode === 'register' && (
              <>
                <Input
                  label="ФИО"
                  value={fullName}
                  onChange={(event) => setFullName(event.target.value)}
                  placeholder="Иванова Анна"
                  autoComplete="name"
                  required
                  icon={<IconUser size={18} />}
                />

                <div>
                  <Text variant="caption" className="mb-1.5 block">
                    Роль
                  </Text>
                  <div className="grid grid-cols-2 gap-2">
                    {(['trainer', 'client'] as const).map((value) => (
                      <Button
                        key={value}
                        type="button"
                        variant={role === value ? 'primary' : 'outline'}
                        block
                        onClick={() => setRole(value)}
                        aria-pressed={role === value}
                      >
                        {value === 'trainer' ? 'Я тренер' : 'Я клиент'}
                      </Button>
                    ))}
                  </div>
                </div>

                {role === 'client' && (
                  <Select
                    label="Ваш тренер"
                    value={trainerId ?? ''}
                    onChange={(event) => setTrainerId(event.target.value ? Number(event.target.value) : null)}
                    required
                  >
                    <option value="">— выберите тренера —</option>
                    {trainers.map((trainer) => (
                      <option key={trainer.id} value={trainer.id}>
                        {trainer.full_name}
                      </option>
                    ))}
                  </Select>
                )}
              </>
            )}

            <Input
              label="Email"
              type="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              placeholder="trainer@example.com"
              autoComplete="email"
              required
              icon={<IconMail size={18} />}
            />

            <Input
              label="Пароль"
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              placeholder="Минимум 6 символов"
              autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
              minLength={6}
              required
              icon={<IconLock size={18} />}
            />

            <Button type="submit" size="lg" block loading={isLoading} className="mt-2">
              {mode === 'login' ? 'Войти' : 'Создать аккаунт'}
            </Button>
          </form>

          <Text variant="caption" className="mt-6 text-center">
            ИИ формирует черновик. Итоговую ответственность за план несёт тренер.
          </Text>
        </section>
      </div>
    </div>
  )
}

function BrandLogo({ dark = false }: { dark?: boolean }) {
  return (
    <div className="flex items-center gap-2.5">
      <span
        className={`grid h-9 w-9 place-items-center rounded-lg shadow-xs ${
          dark ? 'bg-primary text-primary-foreground' : 'bg-white/15 text-white'
        }`}
      >
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round">
          <path d="M6.5 7v10M3.5 9.5v5M17.5 7v10M20.5 9.5v5M6.5 12h11" />
        </svg>
      </span>
      <Text as="span" variant="display-sm" className={`text-lg ${dark ? '' : 'text-white'}`}>
        Fitness AI
      </Text>
    </div>
  )
}
