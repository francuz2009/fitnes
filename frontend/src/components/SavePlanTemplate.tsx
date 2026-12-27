import { useState } from 'react'
import { createTrainingTemplate } from '../api/trainingTools'
import { Alert, Button, Card, Input } from './ui'

export function SavePlanTemplate({ planId, canSaveMesocycle }: { planId: number; canSaveMesocycle: boolean }) {
  const [name, setName] = useState('')
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState<string | null>(null)
  const [error, setError] = useState(false)
  const [includeMesocycle, setIncludeMesocycle] = useState(false)

  async function save() {
    if (!name.trim() || busy) return
    setBusy(true)
    setMessage(null)
    try {
      await createTrainingTemplate({
        plan_id: planId, name: name.trim(), description: '',
        include_mesocycle: canSaveMesocycle && includeMesocycle,
      })
      setName('')
      setError(false)
      setMessage('Шаблон сохранён в кабинете тренера.')
    } catch {
      setError(true)
      setMessage('Не удалось сохранить шаблон. Проверьте название и повторите попытку.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <Card className="space-y-3 p-4">
      <h2 className="font-semibold">Сохранить как шаблон</h2>
      <form className="space-y-3" onSubmit={(event) => { event.preventDefault(); void save() }}>
        <Input
          aria-label="Название шаблона"
          placeholder="Название шаблона"
          value={name}
          maxLength={200}
          onChange={(event) => setName(event.target.value)}
        />
        {canSaveMesocycle && (
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={includeMesocycle}
              onChange={(event) => setIncludeMesocycle(event.target.checked)} />
            Сохранить весь мезоцикл
          </label>
        )}
        <Button type="submit" variant="outline" loading={busy} disabled={!name.trim()}>
          Сохранить шаблон
        </Button>
      </form>
      {message && <Alert tone={error ? 'danger' : 'success'}>{message}</Alert>}
    </Card>
  )
}
