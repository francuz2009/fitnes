import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { acceptInvite, getPasswordPolicy, resetPassword } from '../api'
import { Alert, Button, Text } from '../components/ui'
import { AuthLayout } from '../components/AuthLayout'
import { PasswordField } from '../components/PasswordField'

/** Общий экран установки пароля: сброс пароля и приглашение тренера. */
export type SetPasswordMode = 'reset' | 'invite'

const COPY: Record<SetPasswordMode, { title: string; description: string; cta: string }> = {
  reset: {
    title: 'Новый пароль',
    description: 'Придумайте новый пароль для входа в аккаунт.',
    cta: 'Сохранить пароль',
  },
  invite: {
    title: 'Пароль для тренера',
    description: 'Вас пригласили как тренера. Задайте пароль, чтобы активировать доступ.',
    cta: 'Активировать доступ',
  },
}

export default function SetPasswordPage({ mode }: { mode: SetPasswordMode }) {
  const [params] = useSearchParams()
  const token = params.get('token')
  const copy = COPY[mode]

  const [policy, setPolicy] = useState({ minLength: 8, classesRequired: 3 })
  const [password, setPassword] = useState('')
  const [repeat, setRepeat] = useState('')
  const [state, setState] = useState<'idle' | 'saving' | 'done' | 'error'>('idle')
  const [error, setError] = useState('')

  useEffect(() => {
    getPasswordPolicy()
      .then((data) => setPolicy({ minLength: data.min_length, classesRequired: data.classes_required }))
      .catch(() => {
        // Политику не получили — работаем с дефолтом, сервер всё равно проверит.
      })
  }, [])

  const submit = async (event: React.FormEvent) => {
    event.preventDefault()
    setError('')

    if (!token) {
      setError('В ссылке нет токена. Запросите письмо заново.')
      return
    }
    if (password !== repeat) {
      setError('Пароли не совпадают')
      return
    }

    setState('saving')
    try {
      if (mode === 'reset') await resetPassword(token, password)
      else await acceptInvite(token, password)
      setState('done')
    } catch (submitError: unknown) {
      const apiError = submitError as { response?: { data?: { detail?: string } } }
      setError(apiError.response?.data?.detail ?? 'Не удалось сохранить пароль.')
      setState('error')
    }
  }

  if (!token) {
    return (
      <AuthLayout title={copy.title}>
        <div className="space-y-4">
          <Alert tone="danger">Ссылка неполная: нет токена. Запросите письмо заново.</Alert>
          <Button href="/forgot-password" block size="lg">
            Запросить новую ссылку
          </Button>
        </div>
      </AuthLayout>
    )
  }

  if (state === 'done') {
    return (
      <AuthLayout title={copy.title}>
        <div className="space-y-4">
          <Alert tone="success" title="Готово">
            Пароль сохранён. Войдите с новым паролем.
          </Alert>
          <Button href="/" block size="lg">
            Ко входу
          </Button>
        </div>
      </AuthLayout>
    )
  }

  return (
    <AuthLayout title={copy.title} description={copy.description}>
      <form onSubmit={submit} className="space-y-4">
        <PasswordField
          label="Новый пароль"
          value={password}
          onChange={setPassword}
          policy={policy}
          autoComplete="new-password"
        />
        <PasswordField
          label="Повторите пароль"
          value={repeat}
          onChange={setRepeat}
          policy={policy}
          autoComplete="new-password"
          showMeter={false}
          error={repeat && repeat !== password ? 'Пароли не совпадают' : undefined}
        />
        {error ? <Alert tone="danger">{error}</Alert> : null}
        <Button
          type="submit"
          block
          size="lg"
          loading={state === 'saving'}
          disabled={!password || password !== repeat}
        >
          {copy.cta}
        </Button>
        <Text variant="caption" className="text-center">
          <Link to="/" className="font-semibold text-primary hover:underline">
            Вернуться ко входу
          </Link>
        </Text>
      </form>
    </AuthLayout>
  )
}
