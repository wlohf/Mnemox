"""Owner-scoped coach history, tool receipts, and lossless-first compaction."""
from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chat import ChatConversation, ChatMessage, ChatToolCall, ChatTurn
from app.models.memory import ConversationSummary
from app.services.context_builder import estimate_tokens
from app.utils.prompt_safety import wrap_untrusted_context


@dataclass(frozen=True)
class HistoryMessage:
    id: int
    role: str
    content: str

    def wire(self) -> dict:
        return {'role': self.role, 'content': self.content}


async def load_coach_history(db: AsyncSession, user_id: int, conversation_id: int | None,
                             *, exclude_turn_id: str | None = None) -> list[HistoryMessage]:
    """Never trust client-supplied history; scope it to owned, persisted messages."""
    if conversation_id is None:
        return []
    conv = await db.scalar(select(ChatConversation).where(
        ChatConversation.id == conversation_id, ChatConversation.user_id == user_id))
    if conv is None:
        raise HTTPException(status_code=404, detail='对话不存在')
    rows = (await db.scalars(select(ChatMessage).where(
        ChatMessage.conversation_id == conversation_id).order_by(ChatMessage.id))).all()
    rows = [m for m in rows if m.role in ('user', 'assistant') and (m.content or '').strip()
            and m.status in ('completed', 'interrupted')
            and (exclude_turn_id is None or m.turn_id != str(exclude_turn_id))]
    # The last five assistant messages carry compact tool receipts; a detailed
    # result is recovered through get_tool_result by owner and record ID.
    assistants = [m.id for m in rows if m.role == 'assistant'][-5:]
    receipt_by_id: dict[int, list[ChatToolCall]] = defaultdict(list)
    if assistants:
        receipts = (await db.scalars(select(ChatToolCall).where(
            ChatToolCall.user_id == user_id, ChatToolCall.conversation_id == conversation_id,
            ChatToolCall.message_id.in_(assistants)).order_by(
                ChatToolCall.round, ChatToolCall.call_index))).all()
        for item in receipts:
            receipt_by_id[item.message_id].append(item)
    out = []
    for message in rows:
        content = message.content
        if message.id in receipt_by_id:
            summaries = [f'{receipt.result_digest}（记录 #{receipt.id}；可用 get_tool_result 展开）'
                         for receipt in receipt_by_id[message.id]]
            content += '\n\n[本轮查询记录]\n' + '\n'.join(summaries) + '\n[/本轮查询记录]'
        out.append(HistoryMessage(message.id, message.role, content))
    # The Messages API requires a user-leading history; preserve full turn pairs.
    first_user = next((i for i, message in enumerate(out) if message.role == 'user'), len(out))
    return out[first_user:]


async def persist_tool_receipts(user_id: int, conversation_id: int | None,
                                turn_id: str, records: list[dict], *,
                                stop_reason: str | None = None, sessionmaker=None) -> None:
    if not conversation_id or (not records and not stop_reason):
        return
    if sessionmaker is None:
        from app.database import async_session_maker
        sessionmaker = async_session_maker
    async with sessionmaker() as db:
        conv = await db.scalar(select(ChatConversation).where(
            ChatConversation.id == conversation_id, ChatConversation.user_id == user_id))
        if conv is None:
            raise HTTPException(404, '对话不存在')
        response = await db.scalar(select(ChatMessage).where(
            ChatMessage.conversation_id == conversation_id, ChatMessage.turn_id == str(turn_id),
            ChatMessage.role == 'assistant'))
        if response is None:
            raise HTTPException(409, '对话回复不存在')
        turn = await db.get(ChatTurn, str(turn_id))
        if turn and turn.user_id == user_id and stop_reason:
            turn.stop_reason = stop_reason[:24]
        existing = set((await db.scalars(select(ChatToolCall.call_id).where(
            ChatToolCall.user_id == user_id, ChatToolCall.conversation_id == conversation_id,
            ChatToolCall.turn_id == str(turn_id)))).all())
        for r in records:
            call_id = str(r['call_id'])[:128]
            if call_id in existing:
                continue
            existing.add(call_id)
            db.add(ChatToolCall(
                user_id=user_id, conversation_id=conversation_id,
                message_id=response.id, turn_id=str(turn_id),
                call_id=call_id, round=int(r.get('round', 0)),
                call_index=int(r.get('call_index', 0)),
                tool_name=str(r.get('tool_name', ''))[:80],
                args=json.dumps(r.get('args', {}), ensure_ascii=False),
                status=str(r.get('status', 'error'))[:20],
                result_text=str(r.get('result_text', ''))[:32000],
                result_digest=str(r.get('result_digest', ''))[:300],
                sources=json.dumps(r.get('sources', []), ensure_ascii=False),
                draft_id=r.get('draft_id'), duration_ms=int(r.get('duration_ms', 0)),
            ))
        await db.commit()


async def tool_process_for_messages(db: AsyncSession, user_id: int, conversation_id: int,
                                    messages: list[ChatMessage]) -> dict[int, list[dict]]:
    ids = [message.id for message in messages if message.role == 'assistant']
    if not ids:
        return {}
    records = (await db.scalars(select(ChatToolCall).where(
        ChatToolCall.user_id == user_id,
        ChatToolCall.conversation_id == conversation_id,
        ChatToolCall.message_id.in_(ids)).order_by(
            ChatToolCall.round, ChatToolCall.call_index))).all()
    result: dict[int, list[dict]] = defaultdict(list)
    for entry in records:
        try:
            args = json.loads(entry.args or '{}')
            sources = json.loads(entry.sources or '[]')
        except ValueError:
            args, sources = {}, []
        from app.services.tool_registry import COACH_READ_TOOLS, COACH_DRAFT_TOOLS
        spec = COACH_READ_TOOLS.get(entry.tool_name) or COACH_DRAFT_TOOLS.get(entry.tool_name)
        result[entry.message_id].append({
            'call_id': entry.call_id, 'tool': entry.tool_name,
            'label': (spec.label if spec else entry.tool_name), 'preview': str(args.get('query', ''))[:160],
            'status': entry.status, 'summary': entry.result_digest,
            'duration_ms': entry.duration_ms, 'round': entry.round,
            'sources': sources if isinstance(sources, list) else [],
        })
    return result


async def proactive_compact_conversation(db: AsyncSession, user_id: int,
                                         conversation_id: int) -> bool:
    """Best-effort after-reply 70% digest, idempotent via coverage cursor."""
    history = await load_coach_history(db, user_id, conversation_id)
    if len(history) < 4:
        return False
    from app.ai.factory import AIProviderFactory
    provider = await AIProviderFactory.create_provider(
        db=db, user_id=user_id, scenario='chat_main')
    # Precompaction runs off-stream with an intentionally small system prompt.
    _, _, count = await prepare_context_window(
        db, user_id, conversation_id, history,
        {'role': 'user', 'content': ''},
        '你是学习教练。', provider, trigger_ratio=0.7)
    return count > 0


async def get_tool_receipt(db: AsyncSession, user_id: int, receipt_id: int):
    return await db.scalar(select(ChatToolCall).where(
        ChatToolCall.id == receipt_id, ChatToolCall.user_id == user_id))


async def prepare_context_window(db: AsyncSession, user_id: int, conversation_id: int | None,
                                 history: list[HistoryMessage], current: dict,
                                 system_prompt: str, provider, *,
                                 trigger_ratio: float = 0.8) -> tuple[list[dict], str, int]:
    """At 80% compact older turns to an AI digest, targeting 50%.

    No original database content is deleted. Summary is advanced *only after*
    the AI has processed the complete skipped prefix; failures fail closed
    rather than silently drop context.
    """
    from app.ai.model_profile import compute_budget, resolve_profile
    profile = getattr(provider, 'model_profile', None) or resolve_profile(
        getattr(provider, 'base_url', ''), getattr(provider, 'model', 'unknown'),
        user={'context_window': getattr(provider, 'max_context_tokens', None)})
    budget = compute_budget(profile)
    summary = None
    covers = 0
    if conversation_id:
        summary = await db.scalar(select(ConversationSummary).where(
            ConversationSummary.user_id == user_id,
            ConversationSummary.conversation_id == conversation_id))
        if summary and summary.covers_until_message_id:
            covers = summary.covers_until_message_id
    pending = [m for m in history if m.id > covers]
    existing_summary = (summary.summary or '') if summary and covers else ''
    prefix = ('\n[较早对话的 AI 累计摘要]\n' + wrap_untrusted_context(
        '对话历史摘要', existing_summary, source='conversation_digest') +
        '\n[/较早对话的 AI 累计摘要]') if existing_summary else ''
    input_tokens = estimate_tokens(system_prompt + prefix) + sum(
        estimate_tokens(str(m.content)) + 6 for m in pending) + estimate_tokens(
            json.dumps(current, ensure_ascii=False)) + 32
    if input_tokens < int(budget.effective_context * trigger_ratio):
        return [m.wire() for m in pending] + [current], system_prompt + prefix, 0

    target = budget.compact_to - estimate_tokens(system_prompt + prefix) - (
        estimate_tokens(json.dumps(current, ensure_ascii=False)) + 48)
    if target <= 0:
        raise HTTPException(422, '必要指令与当前问题已占满上下文，请缩短输入')
    kept_reversed: list[HistoryMessage] = []
    remaining = target
    for message in reversed(pending):
        cost = estimate_tokens(message.content) + 6
        if cost > remaining:
            break
        kept_reversed.append(message)
        remaining -= cost
    kept = list(reversed(kept_reversed))
    # Drop any orphan assistant at the boundary and summarize it too.
    while kept and kept[0].role != 'user':
        kept.pop(0)
    dropped = pending[:len(pending) - len(kept)]
    if not dropped:
        raise HTTPException(422, '最新消息超过上下文压缩目标，请缩短当前内容')
    if not conversation_id:
        raise HTTPException(422, '需要先创建对话以安全整理历史消息')
    from app.services.conversation_digest import digest_history_slice
    updated = await digest_history_slice(provider=provider, previous=existing_summary,
                                         messages=dropped)
    if not updated:
        raise HTTPException(503, '暂时无法生成对话摘要，旧消息未删除，请重试')
    cursor = dropped[-1].id
    if not summary:
        summary = ConversationSummary(user_id=user_id, conversation_id=conversation_id,
                                      summary=updated[:600], covers_until_message_id=cursor)
        db.add(summary)
    else:
        summary.summary = updated[:600]
        summary.covers_until_message_id = cursor
    # Caller owns the request transaction. Streaming chat explicitly commits
    # this durable coverage cursor before it releases its DB session.
    await db.flush()
    rewritten = system_prompt + '\n[较早对话的 AI 累计摘要]\n' + wrap_untrusted_context(
        '对话历史摘要', updated, source='conversation_digest') + '\n[/较早对话的 AI 累计摘要]'
    return [m.wire() for m in kept] + [current], rewritten, len(dropped)
