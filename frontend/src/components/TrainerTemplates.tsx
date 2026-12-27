import { useEffect, useState } from 'react'
import type { Client } from '../api'
import {
  applyTrainingTemplate, createTrainingTemplate, deleteTrainingTemplate, getTrainingTemplates,
} from '../api/trainingTools'
import type { TrainingTemplate } from '../api/trainingTools'
import { Alert, Button, Card, Input, Select, Spinner } from './ui'

export function TrainerTemplates({ clients, onOpenPlan }: {
  clients: Client[]
  onOpenPlan: (id: number) => void
}) {
  const [templates, setTemplates] = useState<TrainingTemplate[]>([])
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [reload, setReload] = useState(0)
  const [planId, setPlanId] = useState('')
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [clientId, setClientId] = useState('')
  const [date, setDate] = useState('')
  const [applying, setApplying] = useState<number | null>(null)
  const [deleting, setDeleting] = useState<number | null>(null)

  useEffect(() => {
    let cancelled = false
    getTrainingTemplates().then((items) => {
      if (!cancelled) setTemplates(items)
    }).catch(() => {
      if (!cancelled) setError('Не удалось загрузить шаблоны')
    }).finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [reload])

  const run = async (action: () => Promise<void>) => {
    setBusy(true)
    setError('')
    setMessage('')
    try { await action() } catch { setError('Не удалось выполнить операцию. Проверьте данные и повторите.') }
    finally { setBusy(false) }
  }
  const create = () => run(async () => {
    const item = await createTrainingTemplate({ plan_id: Number(planId), name: name.trim(), description: description.trim() })
    setTemplates((previous) => [item, ...previous])
    setName('')
    setDescription('')
    setPlanId('')
    setMessage('Шаблон создан')
  })
  const remove = (id: number) => run(async () => {
    await deleteTrainingTemplate(id)
    setTemplates((previous) => previous.filter((item) => item.id !== id))
    setDeleting(null)
    setMessage('Шаблон удалён')
  })
  const apply = (id: number) => run(async () => {
    const result = await applyTrainingTemplate(id, { client_id: Number(clientId), week_start_date: date })
    setApplying(null)
    setMessage('План создан из шаблона')
    onOpenPlan(result.plan_id)
  })

  return (
    <div className="space-y-4">
      {error && <Alert tone="danger">{error} <button type="button" className="underline" onClick={() => {
        setError('')
        setLoading(true)
        setReload((value) => value + 1)
      }}>Обновить список</button></Alert>}
      {message && <Alert tone="success">{message}</Alert>}
      <Card className="space-y-3 p-4">
        <h2 className="font-semibold">Создать шаблон из плана</h2>
        <form className="space-y-3" onSubmit={(event) => { event.preventDefault(); void create() }}>
          <Input label="ID исходного плана" type="number" min={1} required value={planId} onChange={(event) => setPlanId(event.target.value)} />
          <Input label="Название" required maxLength={200} value={name} onChange={(event) => setName(event.target.value)} />
          <Input label="Описание" maxLength={1000} value={description} onChange={(event) => setDescription(event.target.value)} />
          <Button type="submit" loading={busy} disabled={!name.trim() || Number(planId) < 1}>Создать</Button>
        </form>
      </Card>
      {loading && <Spinner label="Загружаем шаблоны…" />}
      {!loading && !templates.length && <p className="text-sm text-muted-foreground">Шаблонов пока нет.</p>}
      {templates.map((item) => <Card key={item.id} className="space-y-3 p-4">
        <h3 className="font-semibold">{item.name}</h3>
        <p className="text-sm text-muted-foreground">
          {item.description || 'Без описания'} · {item.source_plan_id ? `План #${item.source_plan_id}` : 'Исходный план удалён'} · Недель: {item.weeks_count}
        </p>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" onClick={() => { setApplying(applying === item.id ? null : item.id); setDeleting(null) }}>Применить</Button>
          <Button variant="ghost" onClick={() => { setDeleting(item.id); setApplying(null) }}>Удалить</Button>
        </div>
        {deleting === item.id && <div className="flex flex-wrap items-center gap-2 text-sm">
          Удалить шаблон?
          <Button variant="outline" loading={busy} onClick={() => void remove(item.id)}>Подтвердить</Button>
          <Button variant="ghost" onClick={() => setDeleting(null)}>Отмена</Button>
        </div>}
        {applying === item.id && <form className="space-y-3" onSubmit={(event) => { event.preventDefault(); void apply(item.id) }}>
          <label className="flex flex-col gap-1 text-sm">Клиент
            <Select label="Клиент" required value={clientId} onChange={(event) => setClientId(event.target.value)}>
              <option value="">Выберите клиента</option>
              {clients.map((client) => <option key={client.id} value={client.id}>{client.full_name}</option>)}
            </Select>
          </label>
          <Input label="Начало недели" type="date" required value={date} onChange={(event) => setDate(event.target.value)} />
          <Button type="submit" loading={busy} disabled={!clientId || !date}>Создать план</Button>
        </form>}
      </Card>)}
    </div>
  )
}
