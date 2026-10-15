import { useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { apiFetch } from '../../services/apiClient'
import { useLocaleStore } from '../../i18n'

export interface CoachPracticeFeedback {
  recorded: boolean
  event_id: number
  evidence_id?: number | null
  turn_id?: string
  verdict: 'correct' | 'partial' | 'wrong'
  concept_name?: string | null
  revoked?: boolean
  chapter_id?: number | null
  mastery_before?: number | null
  mastery_after?: number | null
  mastery_model_version?: string | null
  mastery_reason?: string | null
  assessment_source?: string
}

/** The verdict comes first. Undo remains visible and durable after refresh. */
export function PracticeFeedback({ records }: { records: CoachPracticeFeedback[] }) {
  const en = useLocaleStore(s => s.locale) === 'en-US'
  const client = useQueryClient()
  const [undone, setUndone] = useState<number[]>([])
  const [busy, setBusy] = useState<number | null>(null)
  const [error, setError] = useState<number | null>(null)
  const labels = en
    ? { correct: '✅ Correct', partial: '🟡 Partly correct', wrong: '❌ Not quite' }
    : { correct: '✅ 正确', partial: '🟡 部分正确', wrong: '❌ 不正确' }
  const undo = async (record: CoachPracticeFeedback) => {
    setBusy(record.event_id)
    setError(null)
    try {
      const path = record.evidence_id
        ? `evidence/${record.evidence_id}`
        : `practice-events/${record.event_id}`
      const result = await apiFetch<CoachPracticeFeedback>(`/api/learner-model/${path}`, { method: 'DELETE' })
      if (!result.revoked) throw new Error('Undo not confirmed')
      setUndone(old => [...old, record.event_id])
      await Promise.all([
        client.invalidateQueries({ queryKey: ['learner'] }),
        client.invalidateQueries({ queryKey: ['learning'] }),
        client.invalidateQueries({ queryKey: ['day-progress'] }),
        client.invalidateQueries({ queryKey: ['coach', 'practice-feedback'] }),
      ])
    } catch {
      setError(record.event_id)
    } finally {
      setBusy(null)
    }
  }
  return (
    <div aria-label={en ? 'Practice feedback' : '练习反馈'} style={{ marginTop: 8, display: 'grid', gap: 6 }}>
      {records.map(record => {
        const revoked = record.revoked || undone.includes(record.event_id)
        const hasDelta = !revoked && record.mastery_before != null && record.mastery_after != null &&
          !!record.mastery_model_version && !record.mastery_reason
        return (
          <div key={record.event_id} style={{ fontSize: 12 }}>
            <strong>{labels[record.verdict]}</strong>
            {record.concept_name && <span> · {record.concept_name}</span>}
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, marginTop: 4 }}>
              <span role="status">{revoked
                ? (en ? 'Practice record undone' : '已撤销这次练习记录')
                : hasDelta
                  ? (en ? 'Practice recorded · Estimated chapter mastery' : '已记录一次练习 · 本章估计掌握度') + ` ${Math.round(record.mastery_before!)}% → ${Math.round(record.mastery_after!)}%`
                  : (en ? 'Practice recorded · More practice will help check your mastery' : '已记录一次练习 · 掌握情况待更多练习验证')}</span>
              {!revoked && <button type="button" disabled={busy !== null} onClick={() => void undo(record)}>
                {busy === record.event_id ? (en ? 'Undoing…' : '正在撤销…') : (en ? 'Undo' : '撤销')}
              </button>}
            </div>
            {error === record.event_id && <p role="alert">
              {en ? 'Could not undo this record. Please try again.' : '暂时无法撤销这次记录，请重试。'}
            </p>}
          </div>
        )
      })}
    </div>
  )
}
