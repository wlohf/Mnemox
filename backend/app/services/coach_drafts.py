"""Durable, user-confirmed coach write proposals; model calls never mutate domain data."""
from __future__ import annotations
from app.utils.utc import utc_now_db

import json
from datetime import datetime
from types import SimpleNamespace
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chat import ChatActionDraft, ChatConversation, ChatMessage
from app.services.tool_registry import COACH_DRAFT_TOOLS


def serialize_draft(row: ChatActionDraft) -> dict:
    try:
        payload = json.loads(row.payload)
        result = json.loads(row.result_ref) if row.result_ref else None
    except (ValueError, TypeError):
        payload, result = {}, None
    return {
        'id': row.id, 'conversation_id': row.conversation_id,
        'message_id': row.message_id, 'turn_id': row.turn_id,
        'tool_call_id': row.tool_call_id, 'intent': row.intent,
        'payload': payload, 'status': row.status, 'result': result,
        'created_at': row.created_at.isoformat() if row.created_at else '',
        'decided_at': row.decided_at.isoformat() if row.decided_at else None,
    }


async def create_action_draft(user_id: int, conversation_id: int | None,
                              turn_id: str, tool_call_id: str, intent: str,
                              args: dict, *, sessionmaker=None) -> dict:
    if user_id <= 0 or not conversation_id or not turn_id or not tool_call_id:
        raise ValueError('missing_user_conversation_or_tool_call')
    spec = COACH_DRAFT_TOOLS.get(intent)
    if not spec:
        raise ValueError('unsupported_write_draft')
    payload = spec.validate(args, user_id=user_id)
    if sessionmaker is None:
        from app.database import async_session_maker
        sessionmaker = async_session_maker
    async with sessionmaker() as db:
        owner = await db.scalar(select(ChatConversation.id).where(
            ChatConversation.id == conversation_id, ChatConversation.user_id == user_id))
        if not owner:
            raise ValueError('conversation_not_owned')
        message = await db.scalar(select(ChatMessage).where(
            ChatMessage.conversation_id == conversation_id,
            ChatMessage.turn_id == str(turn_id),
            ChatMessage.role == 'assistant'))
        if message is None:
            raise ValueError('assistant_turn_not_created')
        row = await db.scalar(select(ChatActionDraft).where(
            ChatActionDraft.user_id == user_id, ChatActionDraft.conversation_id == conversation_id,
            ChatActionDraft.turn_id == str(turn_id), ChatActionDraft.tool_call_id == tool_call_id))
        if row is None:
            row = ChatActionDraft(
                user_id=user_id, conversation_id=conversation_id, message_id=message.id,
                turn_id=str(turn_id), tool_call_id=tool_call_id[:128],
                intent=intent, payload=json.dumps(payload, ensure_ascii=False),
                status='pending')
            db.add(row)
            await db.flush()
        await db.commit()
        return serialize_draft(row)


async def get_drafts_for_messages(db: AsyncSession, user_id: int,
                                  conversation_id: int, message_ids: list[int]) -> dict[int, list[dict]]:
    if not message_ids:
        return {}
    rows = (await db.scalars(select(ChatActionDraft).where(
        ChatActionDraft.user_id == user_id,
        ChatActionDraft.conversation_id == conversation_id,
        ChatActionDraft.message_id.in_(message_ids)).order_by(ChatActionDraft.id))).all()
    result: dict[int, list[dict]] = {}
    for row in rows:
        result.setdefault(row.message_id, []).append(serialize_draft(row))
    return result


async def decide_action_draft(db: AsyncSession, user_id: int, draft_id: int,
                              decision: str, edited_payload: dict | None = None) -> dict:
    if decision not in ('confirm', 'dismiss'):
        raise ValueError('unsupported_decision')
    # PostgreSQL FOR UPDATE serializes concurrent confirmations. SQLite writes
    # are serialized; client-side disable is additionally used in the UI.
    row = await db.scalar(select(ChatActionDraft).where(
        ChatActionDraft.id == draft_id, ChatActionDraft.user_id == user_id).with_for_update())
    if row is None:
        raise HTTPException(404, '草案不存在')
    if row.status != 'pending':
        return serialize_draft(row)
    if decision == 'dismiss':
        row.status = 'dismissed'
        row.decided_at = utc_now_db()
        await db.commit()
        return serialize_draft(row)

    # Whitelist parameters. An edited payload is NOT permission to supply
    # arbitrary IDs, invoke other intents, or silently modify old records.
    spec = COACH_DRAFT_TOOLS.get(row.intent)
    if not spec:
        raise HTTPException(422, '草案类型不允许写入')
    candidate = edited_payload if edited_payload is not None else json.loads(row.payload)
    try:
        validated = spec.validate(candidate, user_id=user_id)
    except Exception as exc:
        raise HTTPException(422, '草案参数无效') from exc
    from app.services.agent_service import execute_agent_write_draft
    result = await execute_agent_write_draft(db, user_id, row.intent, validated)
    row.payload = json.dumps(validated, ensure_ascii=False)
    row.status = 'confirmed'
    row.result_ref = json.dumps(result, ensure_ascii=False, default=str)[:16000]
    row.decided_at = utc_now_db()
    await db.commit()
    return serialize_draft(row)
