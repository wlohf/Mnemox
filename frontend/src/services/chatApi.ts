import type { WebSearchMode } from './aiSettingsApi'
import { captureApiSession } from './sessionScope'
import { localeTag } from '../i18n'

export interface ToolProcessEntry {
  call_id: string
  tool: string
  label?: string
  preview?: string
  status?: string
  summary?: string
  duration_ms?: number
  sources?: WebSearchResult[]
  round?: number
}

export interface MemoryEvent {
  id: number
  memory_id: number
  value: string
  action: 'auto_remembered' | 'needs_confirmation'
  status: string
  review_status: string
  confirmed_by?: string
}

export interface ChatActionDraft {
  id: number
  intent: 'create_note' | 'create_goal_tasks' | 'propose_study_plan' | 'add_daily_plan_items' | 'create_review_cards' | 'add_wrong_question'
  conversation_id: number
  message_id?: number
  tool_call_id: string
  payload: Record<string, unknown>
  status: 'pending' | 'confirmed' | 'dismissed' | 'expired'
  result?: Record<string, unknown>
  created_at?: string
}

export interface ChatMessage {
  drafts?: ChatActionDraft[]
  memory_events?: MemoryEvent[]
  process?: ToolProcessEntry[]
  stop_reason?: string
  status?: 'streaming' | 'interrupted' | 'completed' | 'needs_ai'
  turn_id?: string
  role: 'user' | 'assistant'
  content: string
  image_data?: string[]
}

export interface DetectedMaterial {
  id: number
  title: string
}

export interface MemoryIndicator {
  id: number
  category: string
  value: string
  memory_type?: string
}

export interface NoteContextIndicator {
  id: number
  title: string
  excerpt: string
  tags?: string[]
  reason?: string
  score?: number
  retrieval_mode?: string
}

export interface ProgressFeedback {
  feedback_type: 'understanding' | 'persistence' | 'correction_accepted' | 'milestone'
  message: string
  emoji: string
}

export interface WebSearchResult {
  title: string
  url: string
  snippet?: string
  source_provider?: string
  score?: number | null
  published_date?: string | null
  canonical_url?: string | null
  source_domain?: string | null
  credibility_score?: number | null
  rank_score?: number | null
  merged_from_providers?: string[]
}

function enhanceChatErrorMessage(error: string) {
  const text = (error || '').trim()
  if (!text) return '网络错误，请检查后端是否启动'

  const lower = text.toLowerCase()
  if (
    lower.includes('api key 不正确')
    || lower.includes('没有权限')
    || lower.includes('api key 未配置')
    || lower.includes('ai_provider_not_configured')
    || lower.includes('ai 提供商未配置')
  ) {
    return `${text} 请打开“AI 提供商设置”，检查当前供应商的 API Key、Base URL 和验证模型；联网搜索不会单独使用一个搜索 Key。`
  }

  return text
}

/**
 * 通过 SSE 流式发送消息，逐块回调 AI 回复内容
 */
export async function sendMessageStream(
  message: string,
  _history: ChatMessage[],
  onChunk: (chunk: string) => void,
  onDone: () => void,
  onError: (error: string) => void,
  materialIds?: number[],
  onMaterialsDetected?: (materials: DetectedMaterial[]) => void,
  signal?: AbortSignal,
  conversationId?: number,
  imageData?: string[],
  studySessionId?: number,
  chatMode?: string,
  onMemoryIndicators?: (memories: MemoryIndicator[]) => void,
  onNoteContextIndicators?: (notes: NoteContextIndicator[]) => void,
  onProgressFeedback?: (feedback: ProgressFeedback) => void,
  providerName?: string,
  model?: string,
  webSearchEnabled?: boolean,
  webSearchMode?: WebSearchMode,
  webSearchProviderName?: string,
  onWebSearchResults?: (results: WebSearchResult[]) => void,
  onWebSearchNotice?: (notice: string) => void,
  onToolProcess?: (event: ToolProcessEntry & { type: string; reason?: string }) => void,
  onDraftCreated?: (draft: ChatActionDraft) => void,
  onMemoryCreated?: (memory: { id: number; status: string; value: string }) => void,
  onStudySession?: (session: { id: number } | null) => void,
  onTurnId?: (turnId: string) => void,
): Promise<void> {
  const session = captureApiSession()
  try {
    const payload: any = {
      turn_id: crypto.randomUUID(),
      message,
    }
    onTurnId?.(payload.turn_id)
    if (materialIds && materialIds.length > 0) {
      payload.material_ids = materialIds
    }
    if (conversationId) {
      payload.conversation_id = conversationId
    }
    if (imageData && imageData.length > 0) {
      payload.image_data = imageData
    }
    if (studySessionId) {
      payload.study_session_id = studySessionId
    }
    if (chatMode && chatMode !== 'normal') {
      payload.chat_mode = chatMode
    }
    if (providerName) {
      payload.provider_name = providerName
    }
    if (model) {
      payload.model = model
    }
    if (webSearchEnabled) {
      payload.web_search_enabled = true
      if (webSearchMode) {
        payload.web_search_mode = webSearchMode
      }
      if (webSearchProviderName?.trim()) {
        payload.web_search_provider_name = webSearchProviderName.trim()
      }
    }
    const res = await fetch('/api/chat/send', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-Mnemox-Locale': localeTag(),
        'X-Mnemox-Time-Zone': Intl.DateTimeFormat().resolvedOptions().timeZone,
        ...(session.userId === null ? {} : { 'X-Mnemox-User-Id': String(session.userId) }),
      },
      body: JSON.stringify(payload),
      signal: signal ? AbortSignal.any([signal, session.signal]) : session.signal,
      credentials: 'same-origin',
    })
    session.assertActive()

    if (!res.ok) {
      const err = await res.json().catch(() => null)
      session.assertActive()
      const detail = err?.detail
      if (detail?.code === 'AI_PROVIDER_NOT_CONFIGURED' || detail?.code === 'ai_not_configured') {
        onError('__AI_NOT_CONFIGURED__')
        return
      }
      const rawMessage =
        typeof detail === 'string' ? detail : detail?.message || `请求失败 (${res.status})`
      onError(enhanceChatErrorMessage(rawMessage))
      return
    }

    const reader = res.body?.getReader()
    if (!reader) {
      onError('浏览器不支持流式读取')
      return
    }

    const decoder = new TextDecoder()
    let buffer = ''

    while (true) {
      const { done, value } = await reader.read()
      session.assertActive()
      if (done) break

      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      // 保留最后一个可能不完整的行
      buffer = lines.pop() || ''

      for (const line of lines) {
        const trimmed = line.trim()
        if (!trimmed || !trimmed.startsWith('data: ')) continue

        const data = trimmed.slice(6)
        if (data === '[DONE]') {
          onDone()
          return
        }

        try {
          const parsed = JSON.parse(data)
          if (parsed.type === 'study_session') {
            onStudySession?.(parsed.session ?? null)
            continue
          }
          if (parsed.type === 'materials_detected' && parsed.materials) {
            onMaterialsDetected?.(parsed.materials as DetectedMaterial[])
            continue
          }
          if (parsed.type === 'memory_indicators' && parsed.memories) {
            onMemoryIndicators?.(parsed.memories as MemoryIndicator[])
            continue
          }
          if (parsed.type === 'note_context_indicators' && parsed.notes) {
            onNoteContextIndicators?.(parsed.notes as NoteContextIndicator[])
            continue
          }
          if (parsed.type === 'progress_feedback' && parsed.feedback) {
            onProgressFeedback?.(parsed.feedback as ProgressFeedback)
            continue
          }
          if (parsed.type === 'web_search_results') {
            onWebSearchResults?.((parsed.results || []) as WebSearchResult[])
            continue
          }
          if (parsed.type === 'tool_fallback_notice' && parsed.message) {
            onWebSearchNotice?.(String(parsed.message))
            continue
          }
          if (parsed.type === 'memory_created' && parsed.memory) {
            onMemoryCreated?.(parsed.memory)
            continue
          }
          if (parsed.type === 'web_search_notice' && parsed.message) {
            onWebSearchNotice?.(String(parsed.message))
            continue
          }
          if (parsed.type === 'draft_created' && parsed.draft) {
            onDraftCreated?.(parsed.draft as ChatActionDraft)
            continue
          }
          if (['tool_call_started', 'tool_call_finished', 'loop_stopped', 'context_compacted'].includes(parsed.type)) {
            onToolProcess?.(parsed)
            continue
          }
          if (parsed.error) {
            onError(enhanceChatErrorMessage(parsed.error))
            return
          }
          if (parsed.content) {
            onChunk(parsed.content)
          }
        } catch {
          // 忽略解析失败的行
        }
      }
    }

    onError('连接在回复完成前中断，请检查历史记录后重试')
  } catch (e: any) {
    if (session.signal.aborted) return
    if (e?.name === 'AbortError') {
      onError('已停止生成，当前回复尚未完成')
      return
    }
    onError(enhanceChatErrorMessage(e?.message || '网络错误，请检查后端是否启动'))
  }
}
