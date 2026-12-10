import type { WorkoutPlan } from '../types'

interface Props {
  plan: WorkoutPlan
  onReset: () => void
}

const intensityColors = {
  low: 'bg-green-100 text-green-800',
  medium: 'bg-yellow-100 text-yellow-800',
  high: 'bg-red-100 text-red-800',
}

const intensityLabels = {
  low: 'Лёгкая',
  medium: 'Средняя',
  high: 'Высокая',
}

export function WorkoutDisplay({ plan, onReset }: Props) {
  return (
    <div className="max-w-2xl mx-auto p-6 bg-white rounded-2xl shadow-lg">
      <div className="flex justify-between items-start mb-4">
        <div>
          <h1 className="text-3xl font-bold">{plan.title}</h1>
          <span
            className={`inline-block mt-2 px-3 py-1 rounded-full text-sm ${intensityColors[plan.intensity]}`}
          >
            {intensityLabels[plan.intensity]} интенсивность
          </span>
        </div>
        <button
          onClick={onReset}
          className="px-4 py-2 rounded-lg border border-gray-300 hover:bg-gray-50"
        >
          Новая тренировка
        </button>
      </div>

      <p className="text-gray-600 mb-6">{plan.summary}</p>

      <div className="space-y-3">
        {plan.items.map((item, idx) => (
          <div
            key={item.exercise_id}
            className="p-4 bg-gray-50 rounded-xl border border-gray-100"
          >
            <div className="flex justify-between items-start mb-2">
              <div>
                <span className="text-sm text-gray-500">#{idx + 1}</span>
                <h3 className="font-semibold text-lg">{item.name}</h3>
              </div>
              <div className="text-right text-sm text-gray-600">
                <div>
                  {item.sets} × {item.reps}
                </div>
                <div>отдых {item.rest_sec}с</div>
              </div>
            </div>
            {item.coach_note && (
              <p className="text-sm text-blue-700 bg-blue-50 p-2 rounded mt-2">
                💡 {item.coach_note}
              </p>
            )}
          </div>
        ))}
      </div>
    </div>
  )
}
