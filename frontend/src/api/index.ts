export * from './types'

export {
  acceptInvite,
  changePassword,
  getCurrentUser,
  getPasswordPolicy,
  hasSession,
  login,
  logout,
  register,
  requestPasswordReset,
  resendVerification,
  resetPassword,
  restoreSession,
  verifyEmail,
} from './auth'
export type { AuthResult, MessageResponse, PasswordPolicy } from './auth'
export { default as api, getAccessToken, setSessionExpiredHandler } from './client'
export { default } from './client'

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
