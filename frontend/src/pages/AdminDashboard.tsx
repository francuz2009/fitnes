import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { deleteClient, getAllClients, getCurrentUser, getTrainers, logout, reassignClient } from '../api'
import { AppShell } from '../components/AppShell'
import { ToastStack } from '../components/Toast'
import { useToast } from '../components/useToast'
import { Button, Card, EmptyState, Input, Modal, Select, Spinner, Text } from '../components/ui'
import { IconSearch, IconTrash, IconUsers } from '../components/icons'

interface Trainer {
  id: number
  full_name: string
  email: string
}

interface ClientRow {
  id: number
  full_name: string
  email: string
  trainer_id: number | null
}

export default function AdminDashboard() {
  const navigate = useNavigate()
  const [user] = useState(() => getCurrentUser())
  const [toasts, toast] = useToast()
  const [clients, setClients] = useState<ClientRow[]>([])
  const [trainers, setTrainers] = useState<Trainer[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [search, setSearch] = useState('')
  const [pendingDelete, setPendingDelete] = useState<ClientRow | null>(null)
  const [isDeleting, setIsDeleting] = useState(false)

  const handleLogout = async () => {
    // Сервер отзывает refresh-сессию; переход — после ответа.
    await logout()
    navigate('/', { replace: true })
  }

  useEffect(() => {
    if (!user || user.role !== 'admin') {
      navigate('/', { replace: true })
      return
    }
    let cancelled = false
    Promise.all([getAllClients(), getTrainers()])
      .then(([clientList, trainerList]) => {
        if (cancelled) return
        setClients(clientList as ClientRow[])
        setTrainers(trainerList as Trainer[])
      })
      .catch(() => toast.error('Не удалось загрузить данные'))
      .finally(() => {
        if (!cancelled) setIsLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [user, navigate, toast])

  const trainerName = useMemo(() => {
    const map = new Map(trainers.map((trainer) => [trainer.id, trainer.full_name]))
    return (id: number | null) => (id ? map.get(id) ?? 'Не найден' : 'Без тренера')
  }, [trainers])

  const filtered = useMemo(() => {
    const query = search.trim().toLowerCase()
    if (!query) return clients
    return clients.filter(
      (client) =>
        client.full_name.toLowerCase().includes(query) || client.email.toLowerCase().includes(query)
    )
  }, [clients, search])

  const reassign = async (clientId: number, trainerId: number) => {
    if (!trainerId) return
    try {
      await reassignClient(clientId, trainerId)
      setClients((prev) =>
        prev.map((client) => (client.id === clientId ? { ...client, trainer_id: trainerId } : client))
      )
      toast.success('Клиент переназначен')
    } catch {
      toast.error('Не удалось переназначить клиента')
    }
  }

  const confirmDelete = async () => {
    if (!pendingDelete) return
    setIsDeleting(true)
    try {
      await deleteClient(pendingDelete.id)
      setClients((prev) => prev.filter((item) => item.id !== pendingDelete.id))
      toast.success('Клиент удалён')
      setPendingDelete(null)
    } catch {
      toast.error('Не удалось удалить клиента')
    } finally {
      setIsDeleting(false)
    }
  }

  if (!user) return null

  return (
    <>
      <AppShell
        title="Администрирование"
        subtitle="Назначение тренеров, управление клиентами и каталогом."
        role="admin"
        userName={user.full_name}
        onLogout={handleLogout}
      >
        <ToastStack messages={toasts} onDismiss={toast.dismiss} />

        <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center">
          <Stat icon={<IconUsers size={18} />} label="Клиентов" value={clients.length} />
          <Stat icon={<IconUsers size={18} />} label="Тренеров" value={trainers.length} />
          <div className="sm:ml-auto sm:w-72">
            <Input
              aria-label="Поиск клиента"
              placeholder="Поиск клиента…"
              icon={<IconSearch size={16} />}
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </div>
        </div>

        {isLoading ? (
          <Spinner label="Загружаем клиентов…" />
        ) : filtered.length === 0 ? (
          <EmptyState title="Клиенты не найдены" />
        ) : (
          <Card className="overflow-hidden">
            <div className="overflow-x-auto">
              <table className="responsive-table w-full text-left text-sm md:min-w-[720px]">
                <thead className="bg-muted/60">
                  <tr>
                    <th className="px-5 py-3">
                      <Text variant="caption" className="uppercase tracking-wide">Клиент</Text>
                    </th>
                    <th className="px-5 py-3">
                      <Text variant="caption" className="uppercase tracking-wide">Email</Text>
                    </th>
                    <th className="px-5 py-3">
                      <Text variant="caption" className="uppercase tracking-wide">Тренер</Text>
                    </th>
                    <th className="px-5 py-3 text-right">
                      <Text variant="caption" className="uppercase tracking-wide">Действия</Text>
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border/60">
                  {filtered.map((client) => (
                    <tr key={client.id} className="transition hover:bg-muted/40">
                      <td data-label="Клиент" className="px-5 py-3">
                        <Text variant="body" className="font-semibold">
                          {client.full_name}
                        </Text>
                      </td>
                      <td data-label="Email" className="break-all px-5 py-3">
                        <Text variant="body-sm">{client.email}</Text>
                      </td>
                      <td data-label="Тренер" className="px-5 py-3">
                        <div className="flex flex-col gap-1">
                          <Select
                            aria-label={`Тренер клиента ${client.full_name}`}
                            value={client.trainer_id ?? ''}
                            onChange={(event) => reassign(client.id, Number(event.target.value))}
                            className="text-xs"
                          >
                            <option value="">Без тренера</option>
                            {trainers.map((trainer) => (
                              <option key={trainer.id} value={trainer.id}>
                                {trainer.full_name}
                              </option>
                            ))}
                          </Select>
                          <Text variant="caption">{trainerName(client.trainer_id)}</Text>
                        </div>
                      </td>
                      <td className="px-5 py-3 text-right">
                        <Button
                          variant="danger-ghost"
                          size="sm"
                          leadingIcon={<IconTrash size={14} />}
                          onClick={() => setPendingDelete(client)}
                        >
                          Удалить
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        )}
      </AppShell>

      <Modal
        open={pendingDelete !== null}
        title="Удалить клиента?"
        description={
          pendingDelete
            ? `${pendingDelete.full_name} — действие необратимо, планы и история будут недоступны.`
            : undefined
        }
        onClose={() => setPendingDelete(null)}
        footer={
          <>
            <Button variant="outline" onClick={() => setPendingDelete(null)}>
              Отмена
            </Button>
            <Button variant="danger" onClick={confirmDelete} loading={isDeleting}>
              Удалить клиента
            </Button>
          </>
        }
      >
        <Text variant="body-sm">
          Альтернатива удалению — переназначить клиента другому тренеру.
        </Text>
      </Modal>
    </>
  )
}

function Stat({ icon, label, value }: { icon: React.ReactNode; label: string; value: number }) {
  return (
    <Card className="inline-flex w-fit items-center gap-3 px-4 py-3">
      <span className="grid h-10 w-10 place-items-center rounded-lg bg-primary-soft text-primary">{icon}</span>
      <div>
        <Text variant="caption" className="uppercase tracking-wide">
          {label}
        </Text>
        <Text as="p" variant="display-sm" className="tabular-nums">
          {value}
        </Text>
      </div>
    </Card>
  )
}
