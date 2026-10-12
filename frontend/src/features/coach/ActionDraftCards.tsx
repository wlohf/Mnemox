import { useState } from 'react'
import { apiFetch } from '../../services/apiClient'
import type { ChatActionDraft } from '../../services/chatApi'
import type { AgentWriteDraftResponse, AgentWriteIntent } from '../../services/agentApi'
import { WriteDraftDialog } from './WriteDraftDialog'
import { toast } from '../../ui'

const title: Record<ChatActionDraft['intent'], string> = {
  create_note: '准备创建笔记',
  create_goal_tasks: '准备创建学习任务',
  add_daily_plan_items: '准备添加今日计划',
  create_review_cards: '准备创建复习卡',
  add_wrong_question: '准备加入错题本',
}

const existingEditor = new Set(['create_note', 'create_goal_tasks', 'add_daily_plan_items'])

async function decide(draft: ChatActionDraft, action: 'confirm' | 'dismiss', payload?: Record<string, unknown>) {
  return apiFetch<ChatActionDraft>(`/api/chat/action-drafts/${draft.id}/${action}`, {
    method: 'POST',
    ...(action === 'confirm' ? { body: JSON.stringify({ payload }) } : {}),
  })
}

export function ActionDraftCards({ drafts }: { drafts: ChatActionDraft[] }) {
  const [changed, setChanged] = useState<Record<number, ChatActionDraft>>({})
  const [busy, setBusy] = useState(false)
  const [editing, setEditing] = useState<ChatActionDraft | null>(null)
  const [editorPayload, setEditorPayload] = useState<Record<string, unknown>>({})
  const [raw, setRaw] = useState('')
  const resolved = drafts.map(d => changed[d.id] || d)
  if (!resolved.length) return null

  const act = async (draft: ChatActionDraft, action: 'confirm' | 'dismiss',
                     payload?: Record<string, unknown>) => {
    const updated = await decide(draft, action, payload)
    setChanged(previous => ({ ...previous, [draft.id]: updated }))
    return updated
  }
  const perform = async (draft: ChatActionDraft, action: 'confirm' | 'dismiss',
                         payload?: Record<string, unknown>) => {
    setBusy(true)
    try {
      await act(draft, action, payload)
      if (action === 'confirm') toast.success('已按确认内容写入')
      setEditing(null)
    } catch (e) {
      toast.error(e instanceof Error ? e.message : '草案操作失败')
    } finally {
      setBusy(false)
    }
  }
  const openEdit = (draft: ChatActionDraft) => {
    setEditing(draft)
    setEditorPayload(draft.payload)
    setRaw(JSON.stringify(draft.payload, null, 2))
  }
  const pending = resolved.filter(d => d.status === 'pending')

  return (
    <div style={{ display: 'grid', gap: 9, margin: '12px 0' }} aria-label="写入草案">
      {resolved.length > 1 && pending.length > 1 && (
        <div><button type="button" disabled={busy} onClick={() => {
          setBusy(true)
          void (async () => {
            try {
              for (const item of pending) await act(item, 'confirm')
              toast.success('已确认所有待写入草案')
            } catch { toast.error('部分草案写入失败，请逐条核对') }
            finally { setBusy(false) }
          })()
        }}>全部确认（{pending.length} 项）</button></div>
      )}
      {resolved.map(draft => (
        <div key={draft.id} style={{ padding: 12, borderRadius: 10, border: '1px solid var(--mx-border, #ccc)' }}>
          <strong style={{ fontSize: 13 }}>{title[draft.intent] || draft.intent}</strong>
          <p style={{ fontSize: 12, whiteSpace: 'pre-wrap', margin: '8px 0' }}>
            {JSON.stringify(draft.payload, null, 2).slice(0, 1000)}
          </p>
          {draft.status === 'pending' ? (
            <div style={{ display: 'flex', gap: 12, fontSize: 13 }}>
              <button type="button" disabled={busy} onClick={() => void perform(draft, 'confirm')}>确认写入</button>
              <button type="button" disabled={busy} onClick={() => openEdit(draft)}>编辑</button>
              <button type="button" disabled={busy} onClick={() => void perform(draft, 'dismiss')}>不要</button>
            </div>
          ) : <span style={{ fontSize: 12 }}>
            {draft.status === 'confirmed' ? '已写入' : draft.status === 'dismissed' ? '已放弃' : '已过期'}
          </span>}
        </div>
      ))}
      {editing && existingEditor.has(editing.intent) && (
        <WriteDraftDialog
          draft={{
            intent: editing.intent as AgentWriteIntent,
            draft: editorPayload,
            summary: title[editing.intent],
            requires_confirmation: true,
          } as AgentWriteDraftResponse}
          busy={busy}
          onChange={next => setEditorPayload(next.draft)}
          onCancel={() => setEditing(null)}
          onConfirm={() => void perform(editing, 'confirm', editorPayload)}
        />
      )}
      {editing && !existingEditor.has(editing.intent) && (
        <div role="dialog" aria-modal="true" aria-label="修改写入草案"
          style={{ border: '1px solid var(--mx-border, #bbb)', padding: 12, borderRadius: 10 }}>
          <p>请核对并编辑草案字段，只有确认后才会写入。</p>
          <textarea style={{ width: '100%', minHeight: 180 }} value={raw}
            onChange={e => setRaw(e.target.value)} aria-label="草案 JSON 内容" />
          <div style={{ display: 'flex', gap: 12, marginTop: 8 }}>
            <button type="button" disabled={busy} onClick={() => {
              try {
                const parsed = JSON.parse(raw)
                if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) throw new Error()
                void perform(editing, 'confirm', parsed)
              } catch { toast.error('草案格式必须是 JSON 对象') }
            }}>确认写入修改稿</button>
            <button type="button" disabled={busy} onClick={() => setEditing(null)}>取消</button>
          </div>
        </div>
      )}
    </div>
  )
}
