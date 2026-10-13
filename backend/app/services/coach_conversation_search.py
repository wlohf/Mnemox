"""Owner-scoped SQL retrieval across coach conversations.

The privacy toggle is checked server-side on every retrieval. A disabled toggle
restricts both summaries and raw message reads to the current conversation.
"""
from __future__ import annotations
from app.utils.utc import utc_now_db

from collections import defaultdict
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chat import ChatConversation, ChatMessage
from app.models.coach import CoachPreference
from app.models.memory import ConversationSummary
from app.services.context_policy import query_terms, relevance
from app.services.context_builder import estimate_tokens


async def cross_conversation_enabled(db: AsyncSession, user_id: int) -> bool:
    value = await db.scalar(select(CoachPreference.cross_conversation_enabled).where(
        CoachPreference.user_id == user_id))
    return True if value is None else bool(value)


async def _allowed_conversations(db: AsyncSession, user_id: int, current_id: int | None):
    predicate = [ChatConversation.user_id == user_id]
    if not await cross_conversation_enabled(db, user_id):
        if not current_id:
            return []
        predicate.append(ChatConversation.id == current_id)
    return (await db.scalars(select(ChatConversation).where(*predicate)
                             .order_by(ChatConversation.updated_at.desc())
                             .limit(250))).all()


async def recent_conversations_block(db: AsyncSession, user_id: int,
                                     current_id: int | None) -> str:
    if not await cross_conversation_enabled(db, user_id):
        return ''
    cutoff = utc_now_db() - timedelta(days=14)
    conversations = (await db.scalars(select(ChatConversation).where(
        ChatConversation.user_id == user_id,
        ChatConversation.id != current_id if current_id else True,
        ChatConversation.updated_at >= cutoff)
        .order_by(ChatConversation.updated_at.desc()).limit(5))).all()
    if not conversations:
        return ''
    summaries = (await db.scalars(select(ConversationSummary).where(
        ConversationSummary.user_id == user_id,
        ConversationSummary.conversation_id.in_([c.id for c in conversations])))).all()
    by_id = {s.conversation_id: s for s in summaries}
    lines = []
    for conv in conversations:
        summary = by_id.get(conv.id)
        if not summary or not summary.summary:
            continue
        text = (summary.summary or '').replace('\n', ' ')[:80]
        issues = (summary.open_questions or '')[:110]
        date = conv.updated_at.strftime('%m-%d') if conv.updated_at else ''
        line = f'{date} · {conv.title or "对话"} · {text} · 待解决：{issues}'
        if estimate_tokens('\n'.join(lines + [line])) > 600:
            break
        lines.append(line)
    return '\n'.join(lines)


async def search_conversations(db: AsyncSession, user_id: int, query: str,
                               *, current_id: int | None, since: str | None = None,
                               limit: int = 5) -> dict:
    conversations = await _allowed_conversations(db, user_id, current_id)
    if since:
        try:
            threshold = datetime.fromisoformat(since)
        except ValueError:
            threshold = None
        if threshold:
            conversations = [c for c in conversations if c.updated_at and c.updated_at >= threshold]
    if not conversations:
        return {'results': []}
    ids = [c.id for c in conversations]
    summaries = (await db.scalars(select(ConversationSummary).where(
        ConversationSummary.user_id == user_id,
        ConversationSummary.conversation_id.in_(ids)))).all()
    summary_by_id = {row.conversation_id: row for row in summaries}
    # Each message belongs to an owner-verified conversation (not a client ID).
    raw = (await db.scalars(select(ChatMessage).where(
        ChatMessage.conversation_id.in_(ids),
        ChatMessage.status.in_(('completed', 'interrupted')))
        .order_by(ChatMessage.id.desc()).limit(2500))).all()
    by_conv = defaultdict(list)
    for m in raw:
        if (m.content or '').strip():
            by_conv[m.conversation_id].append(m)
    terms = query_terms(query)
    scored = []
    for conv in conversations:
        summary = summary_by_id.get(conv.id)
        summary_text = summary.summary if summary else ''
        matches = [m for m in by_conv[conv.id] if any(t in m.content.lower() for t in terms)]
        score = 2.0 * relevance(query, conv.title or '', summary_text or '')
        if matches:
            score += 1.0 + sum(relevance(query, m.content) for m in matches[:4])
        if not terms or score <= 0:
            continue
        entries = sorted(by_conv[conv.id], key=lambda m: m.id)
        positions = {m.id: i for i, m in enumerate(entries)}
        clips = []
        for hit in matches[:3]:
            i = positions[hit.id]
            clips.append({
                'message_id': hit.id,
                'role': hit.role,
                'excerpt': hit.content[:320],
                'before': entries[i - 1].content[:180] if i > 0 else '',
                'after': entries[i + 1].content[:180] if i + 1 < len(entries) else '',
            })
        scored.append((score, conv.updated_at or datetime.min, {
            'conversation_id': conv.id, 'title': conv.title,
            'updated_at': conv.updated_at.isoformat() if conv.updated_at else '',
            'summary': (summary_text or '')[:600],
            'matches': clips,
        }))
    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return {'query': query, 'results': [entry for _, _, entry in scored[:max(1, min(10, limit))]]}


async def read_conversation(db: AsyncSession, user_id: int, conversation_id: int,
                            *, current_id: int | None, around_message_id: int | None = None,
                            max_messages: int = 10) -> dict:
    permitted = await _allowed_conversations(db, user_id, current_id)
    if conversation_id not in {c.id for c in permitted}:
        return {'error': 'not_found_or_not_permitted'}
    items = (await db.scalars(select(ChatMessage).where(
        ChatMessage.conversation_id == conversation_id,
        ChatMessage.status.in_(('completed', 'interrupted')))
        .order_by(ChatMessage.id))).all()
    items = [m for m in items if m.role in ('user', 'assistant') and (m.content or '').strip()]
    count = max(1, min(20, max_messages))
    if around_message_id is not None:
        ix = next((i for i, m in enumerate(items) if m.id == around_message_id), None)
        if ix is None:
            return {'error': 'message_not_found'}
        start = max(0, min(ix - count // 2, len(items) - count))
    else:
        start = max(0, len(items) - count)
    return {'conversation_id': conversation_id, 'total_messages': len(items),
            'messages': [{'id': m.id, 'role': m.role, 'content': m.content[:4000]}
                         for m in items[start:start + count]]}
