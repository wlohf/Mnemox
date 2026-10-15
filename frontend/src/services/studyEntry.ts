/** One F1 learning-entry route shared by Today, Goals and plan confirmations. */
export interface StudyTaskLink {
  id: number
  goal_id?: number | null
  task_type?: string | null
  status?: string | null
  chapter_id?: number | null
  material_id?: number | null
}

export function studyTaskRoute(task: StudyTaskLink): string {
  if (task.status === 'completed') {
    return task.goal_id ? `/goals?goal=${task.goal_id}` : '/goals'
  }
  if (task.task_type === 'review') return '/review'
  if (task.chapter_id && task.material_id) {
    return `/materials?id=${task.material_id}&chapter=${task.chapter_id}&task=${task.id}`
  }
  return `/pomodoro?task_id=${task.id}`
}
