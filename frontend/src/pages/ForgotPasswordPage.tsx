import { useState } from 'react'
import { Link } from 'react-router-dom'
import { requestPasswordReset } from '../api'
import { Alert, Button, Input, Text } from '../components/ui'
import { AuthLayout } from '../components/AuthLayout'
import { IconMail } from '../components/icons'

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState('')
  const [state, setState] = useState<'idle' | 'sending' | 'sent' | 'error'>('idle')

  const submit = async (event: React.FormEvent) => {
    event.preventDefault()
    setState('sending')
    try {
      await requestPasswordReset(email)
      setState('sent')
    } catch {
      setState('error')
    }
  }

  return (
    <AuthLayout
      title="Сброс пароля"
      description="Укажите email аккаунта — пришлём ссылку для задания нового пароля."
    >
      {state === 'sent' ? (
        <div className="space-y-4">
          <Alert tone="success" title="Письмо отправлено">
            Если такой аккаунт существует, ссылка придёт на почту в течение нескольких минут.
            Ссылка действует 30 минут.
          </Alert>
          <Button href="/" block size="lg">
            Вернуться ко входу
          </Button>
        </div>
      ) : (
        <form onSubmit={submit} className="space-y-4">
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
          {state === 'error' ? (
            <Alert tone="danger">Не удалось отправить письмо. Попробуйте позже.</Alert>
          ) : null}
          <Button type="submit" block size="lg" loading={state === 'sending'}>
            Отправить ссылку
          </Button>
          <Text variant="caption" className="text-center">
            <Link to="/" className="font-semibold text-primary hover:underline">
              Вернуться ко входу
            </Link>
          </Text>
        </form>
      )}
    </AuthLayout>
  )
}
