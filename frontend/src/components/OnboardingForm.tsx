import { useState } from 'react'
import type { UserProfile } from '../types'

interface Props {
  onSubmit: (profile: UserProfile) => void
  isLoading: boolean
}

export function OnboardingForm({ onSubmit, isLoading }: Props) {
  const [step, setStep] = useState(1)
  const [profile, setProfile] = useState<UserProfile>({
    age: 25,
    goal: 'strength',
    workout_type: 'home',
    fitness_per_week: 3,
    additional_sports: [],
    notes: '',
  })

  const sports = ['баскетбол', 'футбол', 'танцы', 'плавание', 'бег', 'йога']

  const toggleSport = (sport: string) => {
    setProfile((p) => ({
      ...p,
      additional_sports: p.additional_sports.includes(sport)
        ? p.additional_sports.filter((s) => s !== sport)
        : [...p.additional_sports, sport],
    }))
  }

  const next = () => setStep((s) => s + 1)
  const prev = () => setStep((s) => s - 1)

  return (
    <div className="max-w-xl mx-auto p-6 bg-white rounded-2xl shadow-lg">
      <div className="mb-6">
        <div className="flex justify-between text-sm text-gray-500 mb-2">
          <span>Шаг {step} из 4</span>
        </div>
        <div className="w-full bg-gray-200 rounded-full h-2">
          <div
            className="bg-blue-600 h-2 rounded-full transition-all"
            style={{ width: `${(step / 4) * 100}%` }}
          />
        </div>
      </div>

      {step === 1 && (
        <div>
          <h2 className="text-2xl font-bold mb-4">Расскажи о себе</h2>
          <label className="block mb-4">
            <span className="text-gray-700">Возраст</span>
            <input
              type="number"
              value={profile.age}
              onChange={(e) => setProfile({ ...profile, age: +e.target.value })}
              className="mt-1 block w-full rounded-lg border-gray-300 border p-2"
              min={10}
              max={90}
            />
          </label>
          <label className="block mb-4">
            <span className="text-gray-700">Цель тренировок</span>
            <select
              value={profile.goal}
              onChange={(e) =>
                setProfile({
                  ...profile,
                  goal: e.target.value as UserProfile['goal'],
                })
              }
              className="mt-1 block w-full rounded-lg border-gray-300 border p-2"
            >
              <option value="strength">Сила</option>
              <option value="hypertrophy">Мышечная масса</option>
              <option value="endurance">Выносливость</option>
              <option value="health">Здоровье</option>
            </select>
          </label>
        </div>
      )}

      {step === 2 && (
        <div>
          <h2 className="text-2xl font-bold mb-4">Где и как часто?</h2>
          <label className="block mb-4">
            <span className="text-gray-700">Место тренировок</span>
            <select
              value={profile.workout_type}
              onChange={(e) =>
                setProfile({
                  ...profile,
                  workout_type: e.target.value as UserProfile['workout_type'],
                })
              }
              className="mt-1 block w-full rounded-lg border-gray-300 border p-2"
            >
              <option value="home">Дома</option>
              <option value="gym">В зале</option>
              <option value="street">На улице</option>
            </select>
          </label>
          <label className="block mb-4">
            <span className="text-gray-700">
              Тренировок в неделю: {profile.fitness_per_week}
            </span>
            <input
              type="range"
              min={1}
              max={7}
              value={profile.fitness_per_week}
              onChange={(e) =>
                setProfile({ ...profile, fitness_per_week: +e.target.value })
              }
              className="mt-1 block w-full"
            />
          </label>
        </div>
      )}

      {step === 3 && (
        <div>
          <h2 className="text-2xl font-bold mb-4">Другие виды спорта</h2>
          <p className="text-gray-600 mb-4">
            Выбери, чем ещё занимаешься (это важно для безопасности)
          </p>
          <div className="flex flex-wrap gap-2">
            {sports.map((sport) => {
              const active = profile.additional_sports.includes(sport)
              return (
                <button
                  key={sport}
                  onClick={() => toggleSport(sport)}
                  className={`px-4 py-2 rounded-full border transition ${
                    active
                      ? 'bg-blue-600 text-white border-blue-600'
                      : 'bg-white text-gray-700 border-gray-300 hover:border-blue-400'
                  }`}
                >
                  {sport}
                </button>
              )
            })}
          </div>
        </div>
      )}

      {step === 4 && (
        <div>
          <h2 className="text-2xl font-bold mb-4">Примечания</h2>
          <p className="text-gray-600 mb-4">
            Например: "сегодня играл в баскетбол, ноги гудят" или "болит плечо"
          </p>
          <textarea
            value={profile.notes}
            onChange={(e) => setProfile({ ...profile, notes: e.target.value })}
            rows={4}
            className="w-full rounded-lg border-gray-300 border p-2"
            placeholder="Расскажи о своём состоянии..."
          />
        </div>
      )}

      <div className="flex justify-between mt-8">
        <button
          onClick={prev}
          disabled={step === 1}
          className="px-6 py-2 rounded-lg border border-gray-300 disabled:opacity-30"
        >
          Назад
        </button>
        {step < 4 ? (
          <button
            onClick={next}
            className="px-6 py-2 rounded-lg bg-blue-600 text-white hover:bg-blue-700"
          >
            Далее
          </button>
        ) : (
          <button
            onClick={() => onSubmit(profile)}
            disabled={isLoading}
            className="px-6 py-2 rounded-lg bg-green-600 text-white hover:bg-green-700 disabled:opacity-50"
          >
            {isLoading ? 'Генерация...' : 'Создать тренировку 🏋️'}
          </button>
        )}
      </div>
    </div>
  )
}
