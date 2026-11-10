from dataclasses import replace
from datetime import datetime, timedelta
import json

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config import settings
from app.database import Base
from app.models.chat import ChatConversation, ChatMessage
from app.models.coach import CoachPreference
from app.models.goal import Goal, Task
from app.models.memory import ConversationSummary
from app.models.progress import OutputEvaluation
from app.models.question import ReviewSchedule
from app.models.user import User
from app.services.context_policy import ContextRequest
from app.services.memory_continuation_service import build_continuation_card

NOW = datetime(2026, 11, 2, 17)  # Shanghai: Nov 3 01:00


@pytest.mark.asyncio
async def test_first_turn_card_is_bounded_grounded_timezone_aware_and_private(monkeypatch):
    monkeypatch.setattr(settings, "MEMORY_CONTINUATION_ENABLED", True)
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with sessions() as db:
        owner = User(username="card-owner", email="card@eval.invalid", hashed_password="x")
        other = User(username="card-other", email="other-card@eval.invalid", hashed_password="x")
        db.add_all([owner, other]); await db.flush()
        pref = CoachPreference(user_id=owner.id, cross_conversation_enabled=True, time_zone="Asia/Shanghai")
        old = ChatConversation(user_id=owner.id, title="递归", updated_at=NOW-timedelta(days=1))
        current = ChatConversation(user_id=owner.id, title="new", updated_at=NOW)
        foreign = ChatConversation(user_id=other.id, title="foreign", updated_at=NOW)
        goal = Goal(user_id=owner.id, title="编程", status="active")
        db.add_all([pref, old, current, foreign, goal]); await db.flush()
        summary = ConversationSummary(user_id=owner.id, conversation_id=old.id,
            summary="上次学递归终止条件；下一步独立写阶乘并跟踪 factorial(3)。"+"可追溯记录。" * 300)
        foreign_summary = ConversationSummary(user_id=other.id, conversation_id=foreign.id,
            summary="其他账户秘密暗号")
        task = Task(goal_id=goal.id, title="独立练习递归", status="in_progress")
        db.add_all([summary, foreign_summary, task]); await db.flush()
        db.add(OutputEvaluation(user_id=owner.id, task_id=task.id, score=60,
            next_actions=json.dumps(["手动跟踪 factorial(3)"]),
            assessment_meta={"comparison": {"comparable": True, "changes": [{"name": "终止条件"}]},
                             "next_step": {"kind": "revise"}}))
        for index, stamp in enumerate([datetime(2026,11,2,18), datetime(2026,11,3,15,59),
                                       datetime(2026,11,3,16), datetime(2026,11,1,10)]):
            db.add(ReviewSchedule(user_id=owner.id, item_type="chapter", item_id=index+1,
                scheduled_date=stamp, status="pending", is_archived=False))
        db.add(ReviewSchedule(user_id=owner.id, item_type="chapter", item_id=99,
            scheduled_date=NOW, status="pending", is_archived=True))
        db.add(ReviewSchedule(user_id=other.id, item_type="chapter", item_id=1,
            scheduled_date=NOW, status="pending", is_archived=False))
        await db.commit()
        request = replace(ContextRequest.from_query("我们上次说到哪了？", now=NOW,
                          time_zone="Asia/Shanghai"), conversation_id=current.id)
        card = await build_continuation_card(db, owner.id, request)
        assert len(card.content["text"]) <= 600
        assert "递归终止条件" in card.content["text"]
        assert "手动跟踪 factorial(3)" in card.content["text"]
        assert "今天待复习（含积压）：3 项" in card.content["text"]
        assert "其他账户秘密暗号" not in card.content["text"]
        assert all(ref.get("version") for ref in card.content["source_refs"])
        assert f"summary:{summary.id}" in {r["source"] for r in card.content["source_refs"]}
        assert await build_continuation_card(db, other.id, request) is None
        pref.cross_conversation_enabled = False
        await db.flush()
        without_history = await build_continuation_card(db, owner.id, request)
        assert not any(r["source"].startswith("summary:") for r in without_history.content["source_refs"])
        db.add(ChatMessage(conversation_id=current.id, role="user", content="第一轮", status="completed"))
        await db.flush()
        assert await build_continuation_card(db, owner.id, request) is None
    await engine.dispose()
