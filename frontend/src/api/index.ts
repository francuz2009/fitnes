export * from './types'

export { login, register, logout, getCurrentUser } from './auth'
export {
  getPlansForClient,
  getPlanDetails,
  approvePlan,
  triggerPlanGeneration,
  checkTaskStatus,
  updatePlan,
} from './plans'
export {
  getExercises,
  createExercise,
  createTemplate,
  getTemplates,
  generateWorkout,
  getTrainerClients,
  getTrainers,
  assignWorkout,
  getAllClients,
  reassignClient,
  deleteClient,
} from './resources'
