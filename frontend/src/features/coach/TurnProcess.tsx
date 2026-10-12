import { useState } from 'react'
import { ChevronDown, ChevronRight, Search, Clock } from 'lucide-react'
import type { ToolProcessEntry } from '../../services/chatApi'

const stopLabel: Record<string, string> = {
  max_rounds: '查询到步数上限，基于已有结果作答',
  context_full: '上下文快满了，基于已有结果作答',
  time_budget: '查询时间到了，基于已有结果作答',
}

export function TurnProcess({ steps, stopReason, active = false }: {
  steps: ToolProcessEntry[]
  stopReason?: string
  active?: boolean
}) {
  const [expanded, setExpanded] = useState(false)
  if (!steps.length && !stopReason) return null
  const latest = steps[steps.length - 1]
  const running = active && latest && !latest.status
  const labels = [...new Set(steps.map(s => s.label || s.tool))]
  return (
    <div style={{ marginTop: 10, fontSize: 12, color: 'var(--mx-text-secondary, #777)' }} aria-live={running ? 'polite' : 'off'}>
      {running && (
        <div role="status" style={{ display: 'flex', alignItems: 'center', gap: 6, padding: '6px 0' }}>
          <Search size={14} /> 正在{latest.label || latest.tool}：{latest.preview || '查找相关记录'} · 第 {latest.round || steps.length} 步
        </div>
      )}
      <button type="button" aria-expanded={expanded} onClick={() => setExpanded(!expanded)}
        style={{ display: 'inline-flex', alignItems: 'center', gap: 4, color: 'inherit' }}>
        {expanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
        查了 {steps.length} 处 · {labels.slice(0, 3).join('、')}
      </button>
      {expanded && (
        <ol style={{ display: 'grid', gap: 6, margin: '8px 0', paddingLeft: 20 }}>
          {steps.map((step, index) => (
            <li key={step.call_id || index}>
              <strong>{step.label || step.tool}</strong>
              {step.preview && <span> · {step.preview}</span>}
              <span> · {step.status === 'error' ? '查询失败' : step.summary || '查询中'}</span>
              {typeof step.duration_ms === 'number' && <span> · <Clock size={12} style={{ display: 'inline' }} /> {step.duration_ms}ms</span>}
              {step.sources?.map(source => source.url && (
                <a key={source.url} href={source.url} target="_blank" rel="noopener noreferrer"
                  style={{ marginLeft: 6, textDecoration: 'underline' }}>{source.title || source.url}</a>
              ))}
            </li>
          ))}
        </ol>
      )}
      {stopReason && <p style={{ margin: '6px 0' }}>{stopLabel[stopReason] || '查询已停止'}</p>}
    </div>
  )
}
