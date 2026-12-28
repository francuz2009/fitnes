import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import {
  getPasswordPolicy,
  getTrainers,
  hasSession,
  login,
  register,
  resendVerification,
  type PasswordPolicy,
} from '../api'
import type { TrainerOption } from '../api'
import { Alert, Button, Input, Select, Text } from '../components/ui'
import { PasswordField } from '../components/PasswordField'
import {
  IconSparkles,
  IconTrending,
  IconUsers,
  IconMail,
  IconUser,
} from '../components/icons'

type Mode = 'login' | 'register' | 'sent'

const DEFAULT_POLICY: PasswordPolicy = {
  min_length: 8,
  max_length: 128,
  classes_required: 3,
  blocked_common: true,
}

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

function extractDetail(error: unknown, fallback: string): string {
  const apiError = error as { response?: { data?: { detail?: unknown } } }
  const detail = apiError.response?.data?.detail
  return typeof detail === 'string' ? detail : fallback
}

export default function AuthPage() {
  const navigate = useNavigate()
  const location = useLocation()
  const from = (location.state as { from?: unknown } | null)?.from
  const destination = typeof from === 'string' && from.startsWith('/dashboard/') ? from : '/dashboard'
  const [mode, setMode] = useState<Mode>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [fullName, setFullName] = useState('')
  const [trainerId, setTrainerId] = useState<number | null>(null)
  const [trainers, setTrainers] = useState<TrainerOption[]>([])
  const [policy, setPolicy] = useState<PasswordPolicy>(DEFAULT_POLICY)
  const [error, setError] = useState('')
  const [isLoading, setIsLoading] = useState(false)
  const [notVerified, setNotVerified] = useState(false)
  const [resent, setResent] = useState(false)
  const [sentMessage, setSentMessage] = useState('')

  useEffect(() => {
    if (hasSession()) navigate(destination, { replace: true })
  }, [navigate, destination])

  useEffect(() => {
    if (mode !== 'register') return
    getTrainers()
      .then(setTrainers)
      .catch(() => setTrainers([]))
    getPasswordPolicy()
      .then(setPolicy)
      .catch(() => {
        // Оставляем дефолтную политику: сервер проверит пароль в любом случае.
      })
  }, [mode])

  const switchMode = (next: Mode) => {
    setMode(next)
    setError('')
    setNotVerified(false)
    setResent(false)
  }

  const submit = async (event: React.FormEvent) => {
    event.preventDefault()
    setError('')
    setNotVerified(false)
    setIsLoading(true)
    try {
      if (mode === 'login') {
        await login(email, password)
        navigate(destination, { replace: true })
        return
      }

      if (!trainerId) {
        setError('Выберите тренера из списка')
        return
      }
      const result = await register(email, password, fullName, trainerId)
      setSentMessage(result.message)
      setMode('sent')
    } catch (err: unknown) {
      const status = (err as { response?: { status?: number } }).response?.status
      setError(extractDetail(err, 'Не удалось выполнить действие. Проверьте данные.'))
      // 403 на входе означает неподтверждённую почту — предлагаем переотправку.
      setNotVerified(status === 403)
    } finally {
      setIsLoading(false)
    }
  }

  const resend = async () => {
    setResent(false)
    try {
      await resendVerification(email)
      setResent(true)
    } catch {
      setError('Не удалось отправить письмо. Попробуйте позже.')
    }
  }

  const isRegister = mode === 'register'
  const isSent = mode === 'sent'

  return (
    <div className="surface-gradient flex min-h-[100dvh] items-center justify-center bg-background px-3 py-5 sm:px-6 sm:py-10">
      <div className="grid w-full min-w-0 max-w-5xl overflow-hidden rounded-2xl border border-border bg-surface shadow-xl lg:grid-cols-[1.1fr_1fr]">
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

        <section className="min-w-0 p-4 sm:p-8 lg:p-10">
          <div className="mb-8 flex lg:hidden">
            <BrandLogo dark />
          </div>

          {!isSent ? (
            <div role="group" aria-label="Выбор формы" className="mb-6 grid grid-cols-2 rounded-xl bg-muted p-1">
              {(['login', 'register'] as const).map((item) => (
                <button
                  key={item}
                  type="button"
                  onClick={() => switchMode(item)}
                  aria-pressed={mode === item}
                  className={`min-h-[44px] rounded-lg px-2 py-2 text-sm font-semibold transition ${
                    mode === item
                      ? 'bg-surface text-foreground shadow-xs'
                      : 'text-muted-foreground hover:text-foreground'
                  }`}
                >
                  {item === 'login' ? 'Вход' : 'Регистрация'}
                </button>
              ))}
            </div>
          ) : null}

          <Text as="h2" variant="display-md">
            {isSent ? 'Проверьте почту' : isRegister ? 'Создайте аккаунт' : 'С возвращением'}
          </Text>
          <Text variant="body-sm" className="mt-1">
            {isSent
              ? 'Мы отправили ссылку для подтверждения адреса.'
              : isRegister
                ? 'Регистрация для клиентов. Тренеров приглашает администратор.'
                : 'Войдите, чтобы продолжить работу с планами.'}
          </Text>

          {error ? (
            <div className="mt-5">
              <Alert tone="danger">{error}</Alert>
            </div>
          ) : null}

          {notVerified ? (
            <div className="mt-3 space-y-2">
              <Button variant="outline" block onClick={resend}>
                Отправить письмо подтверждения ещё раз
              </Button>
              {resent ? <Alert tone="info">Если аккаунт существует, письмо отправлено.</Alert> : null}
            </div>
          ) : null}

          {isSent ? (
            <div className="mt-5 space-y-4">
              <Alert tone="success" title="Аккаунт создан">
                {sentMessage}
              </Alert>
              <Text variant="body-sm">
                Перешли по ссылке из письма? Не забудьте проверить папку «Спам».
              </Text>
              <Button variant="outline" block onClick={() => switchMode('login')}>
                Уже подтвердил — ко входу
              </Button>
            </div>
          ) : (
            <form onSubmit={submit} className="mt-6 space-y-4 sm:space-y-5">
              {isRegister ? (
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

                  <Select
                    label="Ваш тренер"
                    value={trainerId ?? ''}
                    onChange={(event) =>
                      setTrainerId(event.target.value ? Number(event.target.value) : null)
                    }
                    required
                  >
                    <option value="">— выберите тренера —</option>
                    {trainers.map((trainer) => (
                      <option key={trainer.id} value={trainer.id}>
                        {trainer.full_name}
                      </option>
                    ))}
                  </Select>
                  {trainers.length > 0 ? (
                    <p className="text-xs text-muted-foreground">
                      Выберите тренера, который будет проверять ваши планы.
                    </p>
                  ) : null}
                  {trainers.length === 0 ? (
                    <Text variant="caption">
                      Список тренеров пуст — попросите администратора пригласить тренера.
                    </Text>
                  ) : null}
                </>
              ) : null}

              <Input
                label="Email"
                type="email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                placeholder="name@example.com"
                autoComplete="email"
                required
                icon={<IconMail size={18} />}
              />

              {isRegister ? (
                <PasswordField
                  label="Пароль"
                  value={password}
                  onChange={setPassword}
                  policy={{ minLength: policy.min_length, classesRequired: policy.classes_required }}
                  autoComplete="new-password"
                />
              ) : (
                <Input
                  label="Пароль"
                  type="password"
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  autoComplete="current-password"
                  required
                />
              )}

              <Button type="submit" size="lg" block loading={isLoading} className="mt-2">
                {isRegister ? 'Создать аккаунт' : 'Войти'}
              </Button>

              {!isRegister ? (
                <Text variant="caption" className="text-center">
                  <Link to="/forgot-password" className="font-semibold text-primary hover:underline">
                    Забыли пароль?
                  </Link>
                </Text>
              ) : null}
            </form>
          )}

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
