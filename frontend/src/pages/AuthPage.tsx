import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { login, register, getTrainers, getCurrentUser } from '../api'
import { IconAlert, IconSparkles, IconTrending, IconUsers } from '../components/icons'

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
    <div className="app-shell flex min-h-screen items-center justify-center px-4 py-10">
      <div className="grid w-full max-w-5xl overflow-hidden rounded-3xl border border-slate-200/70 bg-white shadow-[0_24px_80px_-32px_rgb(15_23_42_/_0.35)] lg:grid-cols-[1.1fr_1fr]">
        <aside className="relative hidden flex-col justify-between gap-8 bg-gradient-to-br from-emerald-600 via-teal-600 to-slate-900 p-10 text-white lg:flex">
          <div>
            <BrandLogo />
            <h1 className="mt-10 font-display text-3xl font-extrabold leading-tight">
              Персональные тренировочные планы с контролем тренера
            </h1>
            <p className="mt-3 max-w-sm text-sm text-emerald-50/90">
              ИИ предлагает — база упражнений ограничивает — тренер утверждает,
              а система учится на каждом решении.
            </p>
          </div>
          <ul className="space-y-4">
            {highlights.map(({ Icon, title, text }) => (
              <li key={title} className="flex gap-3">
                <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-white/15">
                  <Icon size={18} />
                </span>
                <div>
                  <p className="text-sm font-semibold">{title}</p>
                  <p className="text-xs text-emerald-50/80">{text}</p>
                </div>
              </li>
            ))}
          </ul>
        </aside>

        <section className="p-6 sm:p-10">
          <div className="mb-8 flex lg:hidden">
            <BrandLogo dark />
          </div>

          <div className="mb-6 inline-flex rounded-xl bg-slate-100 p-1">
            {(['login', 'register'] as Mode[]).map((item) => (
              <button
                key={item}
                type="button"
                onClick={() => {
                  setMode(item)
                  setError('')
                }}
                className={`rounded-lg px-4 py-1.5 text-sm font-semibold transition ${
                  mode === item ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-500 hover:text-slate-700'
                }`}
              >
                {item === 'login' ? 'Вход' : 'Регистрация'}
              </button>
            ))}
          </div>

          <h2 className="font-display text-2xl font-extrabold text-slate-900">
            {mode === 'login' ? 'С возвращением' : 'Создайте аккаунт'}
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            {mode === 'login'
              ? 'Войдите, чтобы продолжить работу с планами.'
              : 'Пилотный доступ: 5 тренеров и 30 клиентов.'}
          </p>

          {error ? (
            <div className="mt-5 flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
              <IconAlert size={16} className="mt-0.5" />
              <span>{error}</span>
            </div>
          ) : null}

          <form onSubmit={submit} className="mt-6 space-y-4">
            {mode === 'register' ? (
              <>
                <div>
                  <label className="label" htmlFor="full-name">
                    ФИО
                  </label>
                  <input
                    id="full-name"
                    className="input"
                    value={fullName}
                    onChange={(event) => setFullName(event.target.value)}
                    placeholder="Иванова Анна"
                    autoComplete="name"
                    required
                  />
                </div>
                <div>
                  <label className="label" htmlFor="role">
                    Роль
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    {(['trainer', 'client'] as const).map((value) => (
                      <button
                        key={value}
                        type="button"
                        onClick={() => setRole(value)}
                        className={`rounded-xl border px-4 py-2.5 text-sm font-semibold transition ${
                          role === value
                            ? 'border-emerald-500 bg-emerald-50 text-emerald-800'
                            : 'border-slate-200 bg-white text-slate-600 hover:border-slate-300'
                        }`}
                      >
                        {value === 'trainer' ? 'Я тренер' : 'Я клиент'}
                      </button>
                    ))}
                  </div>
                </div>
                {role === 'client' ? (
                  <div>
                    <label className="label" htmlFor="trainer">
                      Ваш тренер
                    </label>
                    <select
                      id="trainer"
                      className="input"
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
                    </select>
                  </div>
                ) : null}
              </>
            ) : null}

            <div>
              <label className="label" htmlFor="email">
                Email
              </label>
              <input
                id="email"
                type="email"
                className="input"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                placeholder="trainer@example.com"
                autoComplete="email"
                required
              />
            </div>
            <div>
              <label className="label" htmlFor="password">
                Пароль
              </label>
              <input
                id="password"
                type="password"
                className="input"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                placeholder="Минимум 6 символов"
                autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                minLength={6}
                required
              />
            </div>

            <button type="submit" className="btn-primary w-full" disabled={isLoading}>
              {isLoading ? 'Подождите…' : mode === 'login' ? 'Войти' : 'Создать аккаунт'}
            </button>
          </form>

          <p className="mt-6 text-center text-xs text-slate-400">
            ИИ формирует черновик. Итоговую ответственность за план несёт тренер.
          </p>
        </section>
      </div>
    </div>
  )
}

function BrandLogo({ dark = false }: { dark?: boolean }) {
  return (
    <div className="flex items-center gap-2.5">
      <span
        className={`grid h-9 w-9 place-items-center rounded-xl shadow-sm ${
          dark ? 'bg-gradient-to-br from-emerald-500 to-teal-600 text-white' : 'bg-white/15 text-white'
        }`}
      >
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round">
          <path d="M6.5 7v10M3.5 9.5v5M17.5 7v10M20.5 9.5v5M6.5 12h11" />
        </svg>
      </span>
      <span className={`font-display text-lg font-extrabold ${dark ? 'text-slate-900' : 'text-white'}`}>
        Fitness AI
      </span>
    </div>
  )
}
