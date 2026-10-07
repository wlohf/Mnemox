import { useEffect, useRef, useState, type CSSProperties } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowUp, Maximize2, Square, X } from 'lucide-react'
import { Button, IconButton } from '../../ui'
import { getConversationPath } from '../../services/conversationRoute'
import { CoachTurn, UserTurn } from '../coach/Turns'
import { WriteDraftDialog } from '../coach/WriteDraftDialog'
import { useChatController } from '../coach/useChatController'
import { localDay } from '../today/useTodayData'
import { useCompanion } from './companionStore'
import s from './companion.module.css'

/** Today's quick chat continues in one conversation, which also shows up under 教练对话. */
const todayKey = (userId: number) => `mx_quickchat:${userId}:${localDay()}`

function readToday(userId: number): number | null {
  try {
    const id = Number(localStorage.getItem(todayKey(userId)))
    return Number.isSafeInteger(id) && id > 0 ? id : null
  } catch { return null }
}

function rememberToday(userId: number, id: number | null) {
  try {
    if (id) localStorage.setItem(todayKey(userId), String(id))
    else localStorage.removeItem(todayKey(userId))
  } catch { /* the chat still works, it just will not resume */ }
}

export function quickChatTitle(d = new Date()) {
  return `随手问 · ${d.getMonth() + 1}月${d.getDate()}日`
}

export function QuickChat({ userId, style, onBusy, onClose }: {
  userId: number
  style: CSSProperties
  onBusy: (busy: boolean) => void
  onClose: () => void
}) {
  const navigate = useNavigate()
  const [conversationId, setConversationId] = useState<number | null>(() => readToday(userId))
  const context = useCompanion(st => st.context)
  const setContext = useCompanion(st => st.setContext)
  const [text, setText] = useState('')
  const input = useRef<HTMLTextAreaElement>(null)
  const body = useRef<HTMLDivElement>(null)
  const chat = useChatController(conversationId, {
    embedded: true,
    newTitle: quickChatTitle(),
    onConversationCreated: id => { rememberToday(userId, id); setConversationId(id) },
    onConversationMissing: () => { rememberToday(userId, null); setConversationId(null) },
  })

  useEffect(() => { onBusy(chat.busy) }, [chat.busy, onBusy])
  useEffect(() => () => onBusy(false), [onBusy])
  useEffect(() => { input.current?.focus() }, [])
  useEffect(() => {
    const el = body.current
    if (el) el.scrollTop = el.scrollHeight
  }, [chat.messages.length, chat.streaming])

  const send = async () => {
    const question = text.trim()
    if (!question || chat.busy) return
    // The chip is consumed by the question it was attached to.
    const sent = await chat.send(context ? `关于「${context}」：${question}` : question)
    if (sent) {
      setText('')
      if (context) setContext(null)
    }
  }
  const lastAssistant = chat.messages.map(m => m.role).lastIndexOf('assistant')

  return (
    <section
      className={s.panel}
      style={style}
      role="dialog"
      aria-label="和教练聊天"
      onKeyDown={e => {
        if (e.key === 'Escape' && !e.defaultPrevented && !chat.writeDraft) {
          e.preventDefault()
          onClose()
        }
      }}
    >
      <header className={s.panelHead}>
        <span className={s.miniOrb} aria-hidden />
        <span className={s.panelTitle}>
          <strong>教练</strong>
          <span>随手问，记录会保存在“教练对话”里</span>
        </span>
        <IconButton
          label="在完整页面打开"
          size="sm"
          onClick={() => {
            onClose()
            navigate(conversationId ? getConversationPath(conversationId) : '/')
          }}
        >
          <Maximize2 />
        </IconButton>
        <IconButton label="收起" size="sm" onClick={onClose}>
          <X />
        </IconButton>
      </header>

      <div className={s.panelBody} ref={body} aria-live="polite" aria-busy={chat.busy}>
        {chat.messages.length === 0 && !chat.busy ? (
          <p className={s.panelEmpty}>
            {chat.loadingConversation ? '正在打开今天的对话…' : '想问什么都可以。我会结合你的资料、笔记和学习记录来回答。'}
          </p>
        ) : (
          chat.messages.map((m, i) =>
            m.role === 'user' ? (
              <UserTurn key={i} message={m} />
            ) : (
              <CoachTurn
                key={i}
                content={m.content}
                status={m.status}
                last={i === lastAssistant && !chat.busy}
                context={i === lastAssistant && !chat.busy ? chat.turn : undefined}
              />
            ),
          )
        )}
        {chat.busy && <CoachTurn content={chat.streaming} streaming />}
      </div>

      <footer className={s.panelFoot}>
        {context && (
          <span className={s.chip}>
            <span>@{context}</span>
            <button type="button" aria-label="不带上这一条" onClick={() => setContext(null)}>
              <X />
            </button>
          </span>
        )}
        <div className={s.inputRow}>
          <textarea
            ref={input}
            className={s.input}
            rows={1}
            aria-label="问教练"
            placeholder={context ? `关于「${context.slice(0, 14)}」，想问什么？` : '问教练一个问题…'}
            value={text}
            onChange={e => setText(e.target.value)}
            onKeyDown={e => {
              if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                e.preventDefault()
                void send()
              }
            }}
          />
          {chat.busy ? (
            <IconButton label="停止生成" onClick={chat.stop}>
              <Square />
            </IconButton>
          ) : (
            <Button variant="primary" icon={<ArrowUp />} aria-label="发送" disabled={!text.trim() || chat.writeBusy} onClick={() => void send()} />
          )}
        </div>
      </footer>

      <WriteDraftDialog
        draft={chat.writeDraft}
        busy={chat.writeBusy}
        onChange={chat.setWriteDraft}
        onCancel={chat.cancelWrite}
        onConfirm={() => chat.writeDraft && void chat.confirmWrite(chat.writeDraft)}
      />
    </section>
  )
}
