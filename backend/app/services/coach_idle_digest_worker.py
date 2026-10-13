"""Bounded, owner-safe scheduler for idle conversation summaries.

The live request path is unchanged. This worker only adds a digest when the
conversation has been idle >=10 minutes and new messages remain unsummarized.
PostgreSQL advisory transaction locks coordinate across multiple API workers.
"""
from __future__ import annotations
from app.utils.utc import utc_now_db

import asyncio
import logging
from datetime import datetime, timedelta

from sqlalchemy import select, func, exists, text

from app.models.chat import ChatConversation, ChatMessage
from app.models.memory import ConversationSummary
from app.utils.error_safety import safe_exception_summary

logger = logging.getLogger(__name__)

_IDLOCK_NAMESPACE = 620312


async def idle_digest_candidates(db, *, now: datetime | None = None, limit: int = 8):
    cutoff = (now or utc_now_db()) - timedelta(minutes=10)
    summary = select(ConversationSummary.digest_until_message_id).where(
        ConversationSummary.conversation_id == ChatConversation.id,
        ConversationSummary.user_id == ChatConversation.user_id).scalar_subquery()
    latest = select(func.max(ChatMessage.id)).where(
        ChatMessage.conversation_id == ChatConversation.id,
        ChatMessage.role.in_(('assistant', 'user')),
        ChatMessage.status.in_(('completed', 'interrupted'))).scalar_subquery()
    active = exists(select(ChatMessage.id).where(
        ChatMessage.conversation_id == ChatConversation.id,
        ChatMessage.status == 'streaming'))
    rows = (await db.execute(select(ChatConversation.id, ChatConversation.user_id).where(
        ChatConversation.updated_at <= cutoff,
        ~active,
        latest.is_not(None),
        latest > func.coalesce(summary, 0),
    ).order_by(ChatConversation.updated_at.desc())
        .limit(max(1, min(50, limit))))).all()
    return [(int(row[0]), int(row[1])) for row in rows]


async def run_idle_digest_iteration(session_factory, *, now: datetime | None = None,
                                    limit: int = 8) -> dict:
    from app.services.conversation_digest_service import run_conversation_digest

    async with session_factory() as db:
        eligible = await idle_digest_candidates(db, now=now, limit=limit)
    attempted = succeeded = failed = 0
    for conversation_id, user_id in eligible:
        attempted += 1
        async with session_factory() as db:
            try:
                if db.bind is not None and db.bind.dialect.name == 'postgresql':
                    locked = await db.scalar(
                        text('SELECT pg_try_advisory_xact_lock(:ns, :key)'),
                        {'ns': _IDLOCK_NAMESPACE, 'key': conversation_id})
                    if not locked:
                        await db.rollback()
                        continue
                # Recheck idempotency AFTER advisory lock acquisition.
                fresh = await idle_digest_candidates(db, now=now, limit=50)
                if (conversation_id, user_id) not in fresh:
                    await db.rollback()
                    continue
                result = await asyncio.wait_for(
                    run_conversation_digest(db, user_id, conversation_id, force=True), timeout=75)
                await db.commit()
                if result.get('status') == 'digested':
                    succeeded += 1
            except asyncio.CancelledError:
                await db.rollback()
                raise
            except Exception as exc:
                failed += 1
                await db.rollback()
                logger.warning('idle conversation digest failed conversation=%s user=%s error=%s',
                               conversation_id, user_id, safe_exception_summary(exc))
    return {'attempted': attempted, 'digested': succeeded, 'failed': failed}


class CoachIdleDigestWorker:
    def __init__(self, session_factory, *, interval: float = 60.0, batch_size: int = 6):
        self.session_factory = session_factory
        self.interval = interval
        self.batch_size = batch_size
        self._task: asyncio.Task | None = None
        self._stopping = asyncio.Event()

    def start(self):
        if self._task is None or self._task.done():
            self._stopping.clear()
            self._task = asyncio.create_task(self._run(), name='coach-idle-digest')

    async def _run(self):
        while not self._stopping.is_set():
            try:
                await asyncio.wait_for(self._stopping.wait(), timeout=self.interval)
                break
            except asyncio.TimeoutError:
                pass
            try:
                await run_idle_digest_iteration(self.session_factory, limit=self.batch_size)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.warning('idle digest worker iteration error: %s', safe_exception_summary(exc))

    async def stop(self):
        self._stopping.set()
        task = self._task
        if task:
            try:
                await asyncio.wait_for(task, timeout=10)
            except asyncio.TimeoutError:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
            self._task = None
