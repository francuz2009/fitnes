import { useEffect, useState } from 'react'
import { getTrainingProfile, updateTrainingProfile } from '../api/clientProfile'
import type { TrainingGoal, TrainingProfile } from '../api/clientProfile'
import type { FitnessLevel, SportIntensity } from '../api/types'
import { Button, Input, Modal, Select, Textarea } from './ui'

const emptyProfile: TrainingProfile = {
  age: null, sex: null, training_goal: null, fitness_level: null, weekly_sessions: null,
  additional_sport: null, additional_sport_intensity: null, additional_sport_sessions: null,
  free_text_notes: null,
}

const goals: [TrainingGoal, string][] = [
  ['health', 'Общее здоровье и форма'], ['strength', 'Развитие силы'],
  ['hypertrophy', 'Рост мышц'], ['endurance', 'Выносливость'],
]

export function ClientTrainingProfile() {
  const [profile, setProfile] = useState<TrainingProfile>(emptyProfile)
  const [draft, setDraft] = useState<TrainingProfile>(emptyProfile)
  const [open, setOpen] = useState(false)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [reload, setReload] = useState(0)
  const [saved, setSaved] = useState(false)
  const complete = Boolean(profile.age && profile.training_goal && profile.fitness_level && profile.weekly_sessions)

  useEffect(() => {
    let active = true
    getTrainingProfile().then((data) => {
      if (!active) return
      setProfile(data)
      setDraft(data)
      if (!data.age || !data.training_goal || !data.fitness_level || !data.weekly_sessions) setOpen(true)
    }).catch(() => {
      if (active) setError('Не удалось загрузить профиль.')
    }).finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [reload])

  const save = async (event: React.FormEvent) => {
    event.preventDefault()
    if (!draft.age || !draft.training_goal || !draft.fitness_level || !draft.weekly_sessions) {
      setError('Заполните возраст, цель, уровень и число тренировок.')
      return
    }
    if (draft.additional_sport && (!draft.additional_sport_intensity || !draft.additional_sport_sessions)) {
      setError('Укажите интенсивность и частоту дополнительного спорта.')
      return
    }
    const normalized: TrainingProfile = {
      age: draft.age, sex: draft.sex, training_goal: draft.training_goal,
      fitness_level: draft.fitness_level, weekly_sessions: draft.weekly_sessions,
      free_text_notes: draft.free_text_notes?.trim() || null,
      additional_sport: draft.additional_sport?.trim() || null,
      additional_sport_intensity: draft.additional_sport?.trim() ? draft.additional_sport_intensity : null,
      additional_sport_sessions: draft.additional_sport?.trim() ? draft.additional_sport_sessions : null,
    }
    setSaving(true)
    setError('')
    try {
      await updateTrainingProfile(normalized)
      setProfile(normalized)
      setDraft(normalized)
      setOpen(false)
      setSaved(true)
    } catch {
      setError('Не удалось сохранить профиль. Проверьте данные и повторите попытку.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border bg-surface p-4">
        <div className="min-w-0">
          <h2 className="font-semibold">Тренировочный профиль</h2>
          <p className="text-sm text-muted-foreground" aria-live="polite">
            {loading ? 'Загрузка…' : saved ? 'Профиль сохранён.' : complete
              ? 'Данные используются при создании новых планов.'
              : 'Заполните данные для подбора программы.'}
          </p>
        </div>
        {error && !open ? (
          <Button variant="outline" onClick={() => { setLoading(true); setError(''); setReload((value) => value + 1) }}>Повторить загрузку</Button>
        ) : (
          <Button variant="outline" disabled={loading} onClick={() => {
            setDraft(profile); setError(''); setOpen(true)
          }}> {complete ? 'Редактировать' : 'Заполнить профиль'} </Button>
        )}
      </div>
      <Modal open={open} title="Тренировочный профиль"
        description="Эти данные помогут тренеру подобрать программу."
        onClose={() => { if (!saving) { setOpen(false); setError('') } }}>
        <form className="space-y-4" onSubmit={(event) => void save(event)}>
          <Input label="Возраст" type="number" min={10} max={100} required value={draft.age ?? ''}
            onChange={(event) => setDraft({ ...draft, age: event.target.value ? Number(event.target.value) : null })} />
          <Select label="Пол (необязательно)" value={draft.sex ?? ''}
            onChange={(event) => setDraft({ ...draft, sex: (event.target.value || null) as TrainingProfile['sex'] })}>
            <option value="">Не указывать</option>
            <option value="female">Женский</option><option value="male">Мужской</option>
          </Select>
          <Select label="Цель тренировок" required value={draft.training_goal ?? ''}
            onChange={(event) => setDraft({ ...draft, training_goal: (event.target.value || null) as TrainingGoal | null })}>
            <option value="">Выберите цель</option>
            {goals.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </Select>
          <Select label="Опыт тренировок" required value={draft.fitness_level ?? ''}
            onChange={(event) => setDraft({ ...draft, fitness_level: (event.target.value || null) as FitnessLevel | null })}>
            <option value="">Выберите уровень</option>
            <option value="beginner">Начальный</option><option value="intermediate">Средний</option>
            <option value="advanced">Продвинутый</option>
          </Select>
          <Select label="Тренировок в неделю" required value={draft.weekly_sessions ?? ''}
            onChange={(event) => setDraft({ ...draft, weekly_sessions: event.target.value ? Number(event.target.value) : null })}>
            <option value="">Выберите количество</option>
            {[1, 2, 3, 4, 5, 6, 7].map((n) => <option key={n} value={n}>{n}</option>)}
          </Select>
          <Input label="Дополнительный спорт (необязательно)" value={draft.additional_sport ?? ''}
            placeholder="Например, плавание"
            onChange={(event) => setDraft({ ...draft, additional_sport: event.target.value })} />
          {draft.additional_sport?.trim() && <>
            <Select label="Интенсивность спорта" required value={draft.additional_sport_intensity ?? ''}
              onChange={(event) => setDraft({ ...draft, additional_sport_intensity: (event.target.value || null) as SportIntensity | null })}>
              <option value="">Выберите интенсивность</option>
              <option value="low">Низкая</option><option value="moderate">Средняя</option><option value="high">Высокая</option>
            </Select>
            <Select label="Занятий спортом в неделю" required value={draft.additional_sport_sessions ?? ''}
              onChange={(event) => setDraft({ ...draft, additional_sport_sessions: event.target.value ? Number(event.target.value) : null })}>
              <option value="">Выберите количество</option>
              {[1, 2, 3, 4, 5, 6, 7].map((n) => <option key={n} value={n}>{n}</option>)}
            </Select>
          </>}
          <Textarea label="Ограничения и пожелания (необязательно)" rows={3}
            hint="Укажите движения, которых нужно избегать, и другие пожелания для тренера."
            value={draft.free_text_notes ?? ''}
            onChange={(event) => setDraft({ ...draft, free_text_notes: event.target.value })} />
          {error && <p role="alert" className="text-sm text-danger">{error}</p>}
          <Button type="submit" block loading={saving}>Сохранить профиль</Button>
        </form>
      </Modal>
    </>
  )
}
