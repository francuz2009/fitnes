export * from './types'

export { login, register, logout, getCurrentUser } from './auth'
export { default as api } from './client'

export {
  generatePlan,
  triggerPlanGeneration,
  checkTaskStatus,
  getPlansForClient,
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
} from './plans'

export {
  getExercises,
  createExercise,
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
