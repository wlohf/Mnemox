import { apiFetch } from './apiClient'

export type RoadmapStatus = 'needs_diagnosis' | 'not_started' | 'learning' | 'needs_validation' | 'mastered'

export interface RoadmapEvidence {
  id: number
  category: 'direct' | 'indirect' | 'manual' | 'legacy'
  kind: string
  dimension: string | null
  score: number
  reliability: number
  source_type: string
  source_id: string | null
  source_event_id: number | null
  observed_at: string | null
  independent: boolean
  hint_free: boolean
  provenance: 'existing_learner_evidence'
}

export interface RoadmapNode {
  key: string
  title: string
  status: RoadmapStatus
  status_label: string
  required: boolean
  why: string
  status_reason: string
  assessment_criteria: string
  action: { label: string; path: string }
  suggested_prerequisites: string[]
  confirmed_prerequisites: string[]
  blocked: boolean
  dependency_warning: boolean
  review_due: boolean
  concept_ids: number[]
  dimensions: Record<string, { label: string; direct_count: number }>
  evidence: RoadmapEvidence[]
  evidence_counts: { direct: number; indirect_or_manual: number; independent_high_confidence: number }
  task_count: number
}

export interface RoadmapStage {
  key: string
  title: string
  objective: string
  exit_criteria: string
  status: RoadmapStatus
  nodes: RoadmapNode[]
}

export interface LearningRoadmap {
  read_only: true
  template_version: string
  generated_at: string
  direction: {
    key: 'ai_application' | 'english' | 'general'
    title: string
    kind: 'curated_pilot' | 'conservative_fallback'
    is_preview: true
    reason: string
  }
  goal: { id: number; title: string } | null
  goal_options: Array<{ id: number; title: string; direction_key: string }>
  stages: RoadmapStage[]
  summary: {
    required_total: number
    mastered: number
    with_direct_evidence: number
    current_stage_key: string | null
    next_node_key: string | null
    mastered_definition: string
    progress_denominator: string
  }
  limitations: string[]
}

export type RoadmapChoice = 'auto' | 'ai_application' | 'english' | 'general' | `goal:${number}`

export function roadmapQuery(choice: RoadmapChoice) {
  const params = new URLSearchParams()
  if (choice.startsWith('goal:')) params.set('goal_id', choice.slice('goal:'.length))
  else params.set('direction_key', choice)
  return `/api/learning-roadmaps/current?${params.toString()}`
}

export async function getLearningRoadmap(choice: RoadmapChoice = 'auto'): Promise<LearningRoadmap> {
  return apiFetch<LearningRoadmap>(roadmapQuery(choice))
}
