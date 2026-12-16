import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  deleteClient,
  getAllClients,
  getCurrentUser,
  getTrainers,
  logout,
  reassignClient,
} from '../api'
import { AppShell, EmptyState, Spinner } from '../components/AppShell'
import { ToastStack } from '../components/Toast'
import { useToast } from '../components/useToast'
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

  const handleLogout = () => {
    logout()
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

  const remove = async (client: ClientRow) => {
    if (!window.confirm(`Удалить клиента ${client.full_name}? Действие необратимо.`)) return
    try {
      await deleteClient(client.id)
      setClients((prev) => prev.filter((item) => item.id !== client.id))
      toast.success('Клиент удалён')
    } catch {
      toast.error('Не удалось удалить клиента')
    }
  }

  if (!user) return null

  return (
    <AppShell
      title="Администрирование"
      subtitle="Назначение тренеров, управление клиентами и каталогом."
      role="admin"
      userName={user.full_name}
      onLogout={handleLogout}
    >
      <ToastStack messages={toasts} onDismiss={toast.dismiss} />

      <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-center">
        <div className="card inline-flex w-fit items-center gap-3 px-4 py-3">
          <span className="grid h-10 w-10 place-items-center rounded-xl bg-emerald-50 text-emerald-600">
            <IconUsers size={18} />
          </span>
          <div>
            <p className="stat-label">Клиентов</p>
            <p className="stat-value">{clients.length}</p>
          </div>
        </div>
        <div className="card inline-flex w-fit items-center gap-3 px-4 py-3">
          <span className="grid h-10 w-10 place-items-center rounded-xl bg-sky-50 text-sky-600">
            <IconUsers size={18} />
          </span>
          <div>
            <p className="stat-label">Тренеров</p>
            <p className="stat-value">{trainers.length}</p>
          </div>
        </div>
        <div className="relative sm:ml-auto sm:w-72">
          <IconSearch size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
          <input
            className="input pl-9"
            placeholder="Поиск клиента…"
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
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[720px] text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-5 py-3 font-semibold">Клиент</th>
                  <th className="px-5 py-3 font-semibold">Email</th>
                  <th className="px-5 py-3 font-semibold">Тренер</th>
                  <th className="px-5 py-3 text-right font-semibold">Действия</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filtered.map((client) => (
                  <tr key={client.id} className="transition hover:bg-slate-50/70">
                    <td className="px-5 py-3 font-semibold text-slate-800">{client.full_name}</td>
                    <td className="px-5 py-3 text-slate-500">{client.email}</td>
                    <td className="px-5 py-3">
                      <div className="flex flex-col gap-1">
                        <select
                          className="input py-1.5 text-xs"
                          value={client.trainer_id ?? ''}
                          onChange={(event) => reassign(client.id, Number(event.target.value))}
                        >
                          <option value="">Без тренера</option>
                          {trainers.map((trainer) => (
                            <option key={trainer.id} value={trainer.id}>
                              {trainer.full_name}
                            </option>
                          ))}
                        </select>
                        <span className="text-[11px] text-slate-400">{trainerName(client.trainer_id)}</span>
                      </div>
                    </td>
                    <td className="px-5 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => remove(client)}
                        className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-xs font-semibold text-rose-600 transition hover:bg-rose-50"
                      >
                        <IconTrash size={14} />
                        Удалить
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </AppShell>
  )
}
