import { useState } from 'react'
import { ChevronDown, ChevronRight, Search, Clock } from 'lucide-react'
import type { ToolProcessEntry } from '../../services/chatApi'
import { useLocaleStore } from '../../i18n'

const stopLabel: Record<string, string> = {
  max_rounds: '查询到步数上限，基于已有结果作答',
  context_full: '上下文快满了，基于已有结果作答',
  time_budget: '查询时间到了，基于已有结果作答',
}

const stopLabelEn: Record<string, string> = {
  max_rounds: 'Tool step limit reached; answering with existing evidence',
  context_full: 'Context is almost full; answering with existing evidence',
  time_budget: 'Tool time limit reached; answering with existing evidence',
}

const toolNamesEn: Record<string, string> = {
  search_notes: 'Notes', search_materials: 'Materials', read_material: 'Material text',
  search_wrong_questions: 'Mistakes', search_memories: 'Memories',
  search_concepts: 'Concepts', search_learner_state: 'Mastery',
  get_profile: 'Learning profile', get_today_tasks: 'Today tasks',
  get_recent_feedback: 'Feedback', search_conversations: 'Past conversations',
  read_conversation: 'Conversation', get_tool_result: 'Previous result',
  get_review_queue: 'Reviews', get_goals_and_plans: 'Goals and plans',
  get_study_stats: 'Study statistics', fetch_url: 'Web page',
  web_search: 'Web search', create_note: 'Note draft',
  create_goal_tasks: 'Goal draft', propose_study_plan: 'Study plan options',
  add_daily_plan_items: 'Plan draft',
  create_review_cards: 'Review cards', add_wrong_question: 'Mistake draft',
}

export function TurnProcess({ steps, stopReason, active = false }: {
  steps: ToolProcessEntry[]
  stopReason?: string
  active?: boolean
}) {
  const [expanded, setExpanded] = useState(false)
  const en = useLocaleStore(s => s.locale) === 'en-US'
  if (!steps.length && !stopReason) return null
  const latest = steps[steps.length - 1]
  const running = active && latest && !latest.status
  const label = (step: ToolProcessEntry) => en ? (toolNamesEn[step.tool] || step.tool) : (step.label || step.tool)
  const labels = [...new Set(steps.map(label))]
  return (
    <div style={{ marginTop: 10, fontSize: 12, color: 'var(--mx-text-secondary, #777)' }} aria-live={running ? 'polite' : 'off'}>
      {running && (
        <div role="status" style={{ display: 'flex', alignItems: 'center', gap: 6, padding: '6px 0' }}>
          <Search size={14} /> {en ? `Searching ${label(latest)}: ${latest.preview || 'relevant records'} · Step ${latest.round || steps.length}` : `正在${label(latest)}：${latest.preview || '查找相关记录'} · 第 ${latest.round || steps.length} 步`}
        </div>
      )}
      <button type="button" aria-expanded={expanded} onClick={() => setExpanded(!expanded)}
        style={{ display: 'inline-flex', alignItems: 'center', gap: 4, color: 'inherit' }}>
        {expanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
        {en ? `Checked ${steps.length} sources` : `查了 ${steps.length} 处`} · {labels.slice(0, 3).join(en ? ', ' : '、')}
      </button>
      {expanded && (
        <ol style={{ display: 'grid', gap: 6, margin: '8px 0', paddingLeft: 20 }}>
          {steps.map((step, index) => (
            <li key={step.call_id || index}>
              <strong>{label(step)}</strong>
              {step.preview && <span> · {step.preview}</span>}
              <span> · {en ? (step.status === 'error' ? 'Failed' : step.status ? 'Completed' : 'Searching') : step.status === 'error' ? '查询失败' : step.summary || '查询中'}</span>
              {typeof step.duration_ms === 'number' && <span> · <Clock size={12} style={{ display: 'inline' }} /> {step.duration_ms}ms</span>}
              {step.sources?.map(source => source.url && (
                <a key={source.url} href={source.url} target="_blank" rel="noopener noreferrer"
                  style={{ marginLeft: 6, textDecoration: 'underline' }}>{source.title || source.url}</a>
              ))}
            </li>
          ))}
        </ol>
      )}
      {stopReason && <p style={{ margin: '6px 0' }}>{en ? (stopLabelEn[stopReason] || 'Tool search stopped') : (stopLabel[stopReason] || '查询已停止')}</p>}
    </div>
  )
}
