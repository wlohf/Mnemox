"""P01: slow model calls release pooled connections and stale digests cannot win."""
import asyncio
import time
from types import SimpleNamespace

import pytest
import pytest_asyncio
from fastapi import HTTPException
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

import app.models  # noqa: F401
from app.database import Base
from app.models.user import User
from app.models.chat import ChatConversation
from app.models.memory import ConversationSummary
from app.ai.model_profile import resolve_profile
from app.services.coach_chat_store import HistoryMessage, prepare_context_window


@pytest_asyncio.fixture
async def store(tmp_path):
    engine = create_async_engine(
        'sqlite+aiosqlite:///' + str(tmp_path / 'p01.sqlite'),
        pool_size=1, max_overflow=0, pool_timeout=2)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as db:
        user = User(username='p01', email='p01@example.test', hashed_password='x', is_active=True)
        db.add(user)
        await db.flush()
        conversation = ChatConversation(user_id=user.id, title='P01')
        db.add(conversation)
        await db.flush()
        ids = user.id, conversation.id
        await db.commit()
    yield factory, *ids
    await engine.dispose()


def inputs():
    history = [HistoryMessage(100 + i, 'user' if i % 2 == 0 else 'assistant',
                              '数学定义与推导细节。' * 190) for i in range(20)]
    provider = SimpleNamespace(
        model_profile=resolve_profile('https://fake.example', 'fake', user={'context_window': 4000}),
        max_output_tokens=4096)
    return history, provider


@pytest.mark.asyncio
async def test_slow_parallel_models_release_single_pool_connection(store, monkeypatch):
    factory, owner, cid = store
    entered, release = asyncio.Event(), asyncio.Event()
    waiting = 0
    sessions = []

    async def digest(**_kwargs):
        nonlocal waiting
        assert all(not db.in_transaction() for db in sessions if db.info.get('waiting'))
        waiting += 1
        if waiting == 4:
            entered.set()
        await release.wait()
        return '已核实的累计摘要'

    monkeypatch.setattr('app.services.conversation_digest.digest_history_slice', digest)
    history, provider = inputs()

    async def compact():
        async with factory() as db:
            sessions.append(db)
            # prepare_context_window reads and rolls back before entering digest.
            status = {}
            result = await prepare_context_window(
                db, owner, cid, history, {'role': 'user', 'content': '下一题'},
                '教练', provider, compact_status=status)
            await db.commit()
            return result[2]

    jobs = [asyncio.create_task(compact()) for _ in range(4)]
    await asyncio.wait_for(entered.wait(), timeout=5)
    assert all(not db.in_transaction() for db in sessions)
    elapsed = []
    for _ in range(20):
        start = time.perf_counter()
        async with factory() as db:
            assert await db.scalar(select(ChatConversation.id).where(ChatConversation.id == cid)) == cid
        elapsed.append(time.perf_counter() - start)
    p95 = sorted(elapsed)[18]
    print(f'P01 single-connection pool, 4 waiting models, read P95={p95 * 1000:.2f}ms')
    release.set()
    counts = await asyncio.gather(*jobs)
    assert sum(n > 0 for n in counts) == 1
    async with factory() as db:
        rows = (await db.scalars(select(ConversationSummary))).all()
        assert len(rows) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize('change', ['delete', 'newer_digest', 'failure'])
async def test_model_wait_rechecks_owner_and_summary(store, monkeypatch, change):
    factory, owner, cid = store
    history, provider = inputs()

    async def digest(**_kwargs):
        assert not active.in_transaction()
        async with factory() as db:
            if change == 'delete':
                await db.execute(delete(ChatConversation).where(ChatConversation.id == cid))
            elif change == 'newer_digest':
                db.add(ConversationSummary(user_id=owner, conversation_id=cid,
                                           summary='并发更新的摘要', covers_until_message_id=999))
            await db.commit()
        if change == 'failure':
            raise RuntimeError('mock upstream unavailable')
        return '不能覆盖的旧摘要'

    monkeypatch.setattr('app.services.conversation_digest.digest_history_slice', digest)
    async with factory() as active:
        if change == 'delete':
            with pytest.raises(HTTPException) as exc:
                await prepare_context_window(active, owner, cid, history,
                    {'role': 'user', 'content': '下一题'}, '教练', provider)
            assert exc.value.status_code == 404
        else:
            _, _, count = await prepare_context_window(active, owner, cid, history,
                {'role': 'user', 'content': '下一题'}, '教练', provider)
            assert count == 0
            await active.commit()
    async with factory() as db:
        summaries = (await db.scalars(select(ConversationSummary))).all()
        if change == 'newer_digest':
            assert [(s.summary, s.covers_until_message_id) for s in summaries] == [('并发更新的摘要', 999)]
        else:
            assert not summaries
