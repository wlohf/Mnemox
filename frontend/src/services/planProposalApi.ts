import { apiFetch } from './apiClient'

export interface StudyPlanTaskPreview {
  chapter_id: number
  title: string
  planned_date: string
  task_type: 'learn'
  minutes: number | null
}
export interface StudyPlanSchedule {
  tasks: StudyPlanTaskPreview[]
  sessions: number
  finish_date: string
  minutes_per_session: number | null
  deadline: { date: string; on_time: boolean; late_days: number } | null
  warnings: string[]
}
export interface StudyPlanParams {
  weekdays: number[]
  per_session: number
  start_date: string
  chapter_ids: number[]
  deadline: string | null
}
export interface StudyPlanOption {
  key: string
  label: string
  summary: string
  recommended: boolean
  params: StudyPlanParams
  preview: StudyPlanSchedule
}
export interface StudyPlanChapter {
  id: number
  title: string
  estimate: number | null
  confidence: number | null
  coverage: number | null
}
export interface StudyPlanPayload {
  material_title: string
  goal_title: string
  recommended_key: string
  existing_goal_title: string | null
  options: StudyPlanOption[]
  chapters: StudyPlanChapter[]
}
export interface StudyPlanDecision {
  option_key: string
  goal_title: string
  params: StudyPlanParams
  preview?: StudyPlanSchedule
}
export interface StudyPlanResult {
  status: 'confirmed'
  proposal_id: number
  goal: { id: number; title: string; material_id: number | null }
  goal_id: number
  tasks: Array<StudyPlanTaskPreview & { id: number; goal_id: number; status: string }>
  task_ids: number[]
  first_task: (StudyPlanTaskPreview & { id: number; goal_id: number }) | null
}
export interface StudyPlanProposal {
  id: number
  source: string
  status: 'pending' | 'confirmed' | 'dismissed' | 'superseded' | 'expired' | 'stale'
  material_id: number | null
  goal_id: number | null
  revision: number
  preview_hash: string | null
  payload: StudyPlanPayload
  decision: StudyPlanDecision | null
  result: StudyPlanResult | null
  expires_at: string
  created_at: string | null
}
export interface StudyPlanPreviewResponse extends StudyPlanSchedule {
  id: number
  revision: number
  status: string
  preview_hash: string
  decision: StudyPlanDecision
}
export type StudyPlanAdjustments = Partial<StudyPlanParams> & {
  goal_title?: string
}
export async function getStudyPlanProposal(id: number): Promise<StudyPlanProposal> {
  return apiFetch<StudyPlanProposal>('/api/plan-proposals/' + id)
}
export async function previewStudyPlan(id: number, optionKey: string,
  revision: number, adjustments: StudyPlanAdjustments): Promise<StudyPlanPreviewResponse> {
  return apiFetch<StudyPlanPreviewResponse>('/api/plan-proposals/' + id + '/preview', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ option_key: optionKey, revision, adjustments }),
  })
}
export async function confirmStudyPlan(id: number, revision: number,
  previewHash: string, idempotencyKey: string): Promise<StudyPlanResult> {
  return apiFetch<StudyPlanResult>('/api/plan-proposals/' + id + '/confirm', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'Idempotency-Key': idempotencyKey },
    body: JSON.stringify({ revision, preview_hash: previewHash }),
  })
}
export async function dismissStudyPlan(id: number): Promise<StudyPlanProposal> {
  return apiFetch<StudyPlanProposal>('/api/plan-proposals/' + id + '/dismiss', {
    method: 'POST',
  })
}
