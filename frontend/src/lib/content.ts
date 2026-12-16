/** Справочники подписей для данных бэкенда. */

export const MUSCLE_LABELS: Record<string, string> = {
  chest: 'Грудь',
  back: 'Спина',
  shoulders: 'Плечи',
  legs: 'Ноги',
  glutes: 'Ягодицы',
  biceps: 'Бицепс',
  triceps: 'Трицепс',
  forearms: 'Предплечья',
  abs: 'Пресс',
  cardio: 'Кардио',
  quadriceps: 'Квадрицепс',
  hamstrings: 'Бицепс бедра',
  calves: 'Икры',
  lats: 'Широчайшие',
  'middle back': 'Середина спины',
  'lower back': 'Поясница',
  traps: 'Трапеция',
  abdominals: 'Пресс',
  'anterior deltoids': 'Передние дельты',
  core: 'Кор',
}

export const EQUIPMENT_LABELS: Record<string, string> = {
  barbell: 'Штанга',
  dumbbell: 'Гантели',
  dumbbells: 'Гантели',
  cable: 'Блок',
  machine: 'Тренажёр',
  kettlebells: 'Гиря',
  bands: 'Резинка',
  'resistance band': 'Резинка',
  'body only': 'Своё тело',
  bodyweight: 'Своё тело',
  'e-z curl bar': 'EZ-штанга',
  'exercise ball': 'Фитбол',
  'medicine ball': 'Медбол',
  'foam roll': 'Фоам-роллер',
  bench: 'Скамья',
  mat: 'Коврик',
  other: '',
}

export const PATTERN_LABELS: Record<string, string> = {
  squat: 'Приседание',
  hinge: 'Наклон/тяга бедрами',
  lunge: 'Выпад',
  horizontal_push: 'Горизонтальный жим',
  vertical_push: 'Вертикальный жим',
  horizontal_pull: 'Горизонтальная тяга',
  vertical_pull: 'Вертикальная тяга',
  fly: 'Разводка',
  curl: 'Сгибание',
  extension: 'Разгибание',
  crunch: 'Скручивание',
  plank: 'Статика',
  rotation: 'Ротация',
  calf_raise: 'Икры',
  shrug: 'Шраги',
  carry: 'Переноска',
  isolation: 'Изоляция',
  compound: 'Многосуставное',
}

export const LEVEL_LABELS: Record<string, string> = {
  beginner: 'Новичок',
  intermediate: 'Средний',
  advanced: 'Продвинутый',
}

export const PHASE_LABELS: Record<string, string> = {
  calibration: 'Калибровка',
  progress: 'Прогрессия',
  load_progress: 'Разгрузка',
}

export function muscleLabel(value: string): string {
  const key = value.trim().toLowerCase()
  return MUSCLE_LABELS[key] ?? value
}

export function equipmentLabel(value: string): string {
  const key = value.trim().toLowerCase()
  return EQUIPMENT_LABELS[key] ?? value
}

export function patternLabel(value: string | null | undefined): string {
  if (!value) return 'Паттерн не задан'
  return PATTERN_LABELS[value.trim().toLowerCase()] ?? value
}

export function levelLabel(value: string | null | undefined): string {
  if (!value) return 'Уровень не указан'
  return LEVEL_LABELS[value.trim().toLowerCase()] ?? value
}
