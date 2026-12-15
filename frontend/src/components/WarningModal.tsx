interface Props {
  open: boolean
  warnings: string[]
  diffStats?: Record<string, unknown> | null
  onCancel: () => void
  onConfirm: () => void
  isLoading?: boolean
}

export function ApproveWarningModal({
  open,
  warnings,
  diffStats,
  onCancel,
  onConfirm,
  isLoading = false,
}: Props) {
  if (!open) return null

  const hasWarnings = warnings.length > 0
  const changePct = (diffStats as { change_percentage?: number } | null)
    ?.change_percentage

  return (
    <div className="fixed inset-0 z-40 bg-black/50 flex items-center justify-center p-4">
      <div className="bg-white rounded-xl shadow-xl max-w-lg w-full p-6">
        <h2 className="text-xl font-bold text-gray-900 mb-4">
          {hasWarnings
            ? '⚠️ Утвердить план с предупреждениями?'
            : '✅ Утвердить план?'}
        </h2>

        {hasWarnings && (
          <div className="mb-4 p-4 bg-red-50 border border-red-200 rounded-lg">
            <p className="text-sm text-red-800 font-semibold mb-2">
              Rule Engine нашёл проблемы:
            </p>
            <ul className="list-disc list-inside text-sm text-red-900 space-y-1">
              {warnings.map((w, i) => (
                <li key={i}>{w}</li>
              ))}
            </ul>
          </div>
        )}

        {changePct !== undefined && (
          <p className="mb-4 text-sm text-gray-600">
            Изменено полей относительно черновика ИИ:{' '}
            <strong>{changePct.toFixed(1)}%</strong>
            {changePct > 30 && (
              <span className="text-red-600 ml-2">
                (превышает KPI 30% — учтите на будущее)
              </span>
            )}
          </p>
        )}

        <p className="mb-6 text-sm text-gray-600">
          После утверждения клиент увидит план. Ответственность за безопасность
          тренировок лежит на вас.
        </p>

        <div className="flex justify-end gap-3">
          <button
            onClick={onCancel}
            disabled={isLoading}
            className="px-4 py-2 rounded-lg border border-gray-300 text-gray-700 hover:bg-gray-50 disabled:opacity-50"
          >
            Отмена
          </button>
          <button
            onClick={onConfirm}
            disabled={isLoading}
            className="px-4 py-2 rounded-lg bg-green-600 text-white font-semibold hover:bg-green-700 disabled:opacity-50"
          >
            {isLoading ? 'Утверждение...' : 'Утвердить'}
          </button>
        </div>
      </div>
    </div>
  )
}
