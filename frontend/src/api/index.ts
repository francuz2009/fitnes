export * from './types'

export { login, register, logout, getCurrentUser } from './auth'
export { default as api } from './client'

export {
  generatePlan,
  triggerPlanGeneration,
  checkTaskStatus,
  getPlansForClient,
  getMyPlans,
  getPlanDetails,
  updatePlan,
  approvePlan,
  updateExercise,
  deleteExercise,
  replaceExercise,
  addExercise,
  getPlanComments,
  postPlanComment,
  getPlanVersions,
  getPlanVersion,
  revertPlanToVersion,
  getPlanAuditLog,
  regenerateDay,
} from './plans'

export {
  getExercises,
  getExercise,
  createExercise,
  updateExerciseCard,
  getTrainerClients,
  getTrainers,
  getAllClients,
  reassignClient,
  deleteClient,
  getExerciseMedia,
  createExerciseMedia,
  updateExerciseMedia,
  deleteExerciseMedia,
  setPrimaryExerciseMedia,
} from './resources'
export { logClientWorkout, getMySessions } from './workouts'
