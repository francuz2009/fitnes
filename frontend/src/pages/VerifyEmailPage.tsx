import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { resendVerification, verifyEmail } from '../api'
import { Alert, Button, Input, Spinner, Text } from '../components/ui'
import { AuthLayout } from '../components/AuthLayout'
import { IconMail } from '../components/icons'

type State = 'pending' | 'success' | 'error'

export default function VerifyEmailPage() {
  const [params] = useSearchParams()
  const token = params.get('token')
  const [state, setState] = useState<State>(token ? 'pending' : 'error')
  const [message, setMessage] = useState<string>(
    token ? '' : 'В ссылке нет токена подтверждения. Запросите письмо заново.'
  )
  const [email, setEmail] = useState('')
  const [resendState, setResendState] = useState<'idle' | 'sending' | 'sent' | 'error'>('idle')
  const requested = useRef(false)

  useEffect(() => {
    // Токен одноразовый: в StrictMode эффект срабатывает дважды,
    // поэтому повторный запрос блокируем через ref.
    if (!token || requested.current) return
    requested.current = true

    verifyEmail(token)
      .then((data) => {
        setState('success')
        setMessage(data.message)
      })
      .catch((error: unknown) => {
        const apiError = error as { response?: { data?: { detail?: string } } }
        setState('error')
        setMessage(apiError.response?.data?.detail ?? 'Не удалось подтвердить почту.')
      })
  }, [token])

  const resend = useCallback(async () => {
    setResendState('sending')
    try {
      await resendVerification(email)
      setResendState('sent')
    } catch {
      setResendState('error')
    }
  }, [email])

  return (
    <AuthLayout title="Подтверждение почты">
      {state === 'pending' ? <Spinner label="Проверяем ссылку…" /> : null}

      {state === 'success' ? (
        <div className="space-y-4">
          <Alert tone="success" title="Почта подтверждена">
            {message}
          </Alert>
          <Button href="/" block size="lg">
            Войти в аккаунт
          </Button>
        </div>
      ) : null}

      {state === 'error' ? (
        <div className="space-y-4">
          <Alert tone="danger">{message}</Alert>
          <Text variant="body-sm">
            Укажите email, на который регистрировались, — вышлем новую ссылку.
          </Text>
          <Input
            label="Email"
            type="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            autoComplete="email"
            icon={<IconMail size={18} />}
          />
          <Button
            block
            size="lg"
            onClick={resend}
            loading={resendState === 'sending'}
            disabled={!email.trim() || resendState === 'sent'}
          >
            Отправить письмо повторно
          </Button>
          {resendState === 'sent' ? (
            <Alert tone="info">Если аккаунт существует, письмо отправлено.</Alert>
          ) : null}
          {resendState === 'error' ? (
            <Alert tone="danger">Не удалось отправить письмо. Попробуйте позже.</Alert>
          ) : null}
          <Text variant="caption" className="text-center">
            <Link to="/" className="font-semibold text-primary hover:underline">
              Вернуться ко входу
            </Link>
          </Text>
        </div>
      ) : null}
    </AuthLayout>
  )
}
