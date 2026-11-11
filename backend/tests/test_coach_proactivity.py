"""Step 9: routine scheduling, hard caps, cooldowns, migration and tenant bounds."""
from datetime import date, datetime, timedelta
import importlib.util
from pathlib import Path

import pytest
import pytest_asyncio
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

import app.models
from app.database import Base
from app.models.user import User
from app.models.coach import CoachEvent, CoachNudge, CoachPreference
from app.services.coach_proactivity_service import (
    routine_windows, schedule_context, study_window_minutes, nudge_cap, duplicate_message,
    proactive_policy_context, preference_status,
)
from app.services.coach_policy_engine import evaluate_coach_policy
from app.services.coach_preference_service import get_or_create_coach_preferences, update_coach_preferences
from app.services.coach_action_service import create_coach_nudge
from app.services.coach_skills.base import CoachSkillResult

NOW = datetime(2026, 11, 11, 12, 55)


@pytest_asyncio.fixture
async def db():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with async_sessionmaker(engine, expire_on_commit=False)() as session:
        session.add_all([User(id=i, username=f"p{i}", email=f"p{i}@eval.invalid", hashed_password="x") for i in (1, 2)])
        await session.flush()
        yield session
    await engine.dispose()


@pytest.mark.parametrize("level,count", [("quiet",0),("medium",3),("active",5)])
def test_windows_levels_and_stable_jitter(level, count):
    windows = routine_windows(1, NOW.date(), "UTC", level, 1140)
    assert len(windows) == count
    assert windows == routine_windows(1, NOW.date(), "UTC", level, 1140)
    for window in windows:
        hour, minute = map(int, window["time"].split(":"))
        assert 0 <= (window["wake"] - NOW.replace(hour=hour, minute=minute)).total_seconds() <= 1200


def test_close_windows_merge_and_timezone_rollover():
    windows = routine_windows(1, NOW.date(), "Asia/Shanghai", "active", 760)
    assert len(windows) == 4
    assert windows[1]["kinds"] == ["midday", "study"]
    assert windows[0]["wake"].hour in (1,)
    assert len(routine_windows(1, NOW.date(), "UTC", "medium", 840)) == 3  # exactly 90m
    dst = routine_windows(1, date(2026, 11, 1), "America/New_York", "medium", 1140)
    assert dst[0]["wake"].hour == 17


@pytest.mark.parametrize("level,custom,expected", [("quiet",3,0),("medium",99,3),("active",99,5),("active",2,2)])
def test_caps(level, custom, expected):
    assert nudge_cap({"proactivity_level":level,"proactive_enabled":level != "quiet","max_nudges_per_day":custom}) == expected


@pytest.mark.parametrize("a,b,expected", [
    ("复习第12题，理解递归！","复习第99题 理解递归", True),
    ("ＡＢＣ １２３","abc 999", True),
    ("Explain recursion.","Explain recursion!", True),
    ("","",False), ("学习索引","去练习游泳",False),
])
def test_content_normalization(a,b,expected):
    assert duplicate_message(a,b) is expected


def decision(*, concept=7, coach=None, cap=3, level="medium", payload=None):
    return evaluate_coach_policy(
        {"event_type":"learning.priority_detected","source":"agent_runtime","severity":"critical",
         "payload":{"concept_id":concept,"score":0.99,**(payload or {})}},
        {"generated_at":NOW.isoformat(),"coach":coach or {}},
        {"enabled":True,"proactive_enabled":True,"proactivity_level":level,"max_nudges_per_day":cap,
         "min_minutes_between_nudges":0}, [])


@pytest.mark.parametrize("age,blocked", [(2.99,True),(3,False)])
def test_same_skill_concept_boundary(age,blocked):
    result = decision(coach={"recent_nudges":[{"skill_id":"learning_priority","concept_id":7,
        "created_at":(NOW-timedelta(days=age)).isoformat()}]})
    assert result["should_intervene"] is not blocked
    if blocked:
        assert result["reason"] == "skill_concept_cooldown"


def test_different_concept_and_14_day_irrelevant_boundary():
    previous = {"skill_id":"learning_priority","concept_id":8,"created_at":NOW.isoformat()}
    assert decision(coach={"recent_nudges":[previous]})["should_intervene"]
    for age, blocked in [(13.99,True),(14,False)]:
        result = decision(coach={"irrelevant_feedback":[{"concept_id":7,"recorded_at":(NOW-timedelta(days=age)).isoformat()}]})
        assert result["should_intervene"] is not blocked


@pytest.mark.parametrize("level,cap", [("medium",3),("active",5)])
def test_critical_priority_cannot_bypass_proactive_hard_cap(level,cap):
    result=decision(level=level,cap=cap,coach={"today_proactive_count":cap})
    assert result["reason"] == "daily_cap_reached"


def test_one_per_window_and_evening_f11():
    result=decision(payload={"window_key":"one"},coach={"recent_nudges":[{"window_key":"one"}]})
    assert result["reason"] == "window_cap_reached"
    result=decision(payload={"task_type":"review_due","evening_window":True},coach={"recent_f11":True})
    assert result["reason"] == "recent_review_reminder"
    assert decision(payload={"task_type":"review_due","evening_window":False},coach={"recent_f11":True})["should_intervene"]


@pytest.mark.asyncio
async def test_study_median_uses_owned_14_day_evidence_and_task_goal_join(db):
    from app.models.session import StudySession
    from app.models.goal import Goal, Task
    db.add_all([StudySession(user_id=1,started_at=NOW-timedelta(days=1), ended_at=NOW),
                StudySession(user_id=2,started_at=NOW-timedelta(days=1,hours=8), ended_at=NOW),
                StudySession(user_id=1,started_at=NOW-timedelta(days=15,hours=10), ended_at=NOW)])
    goal=Goal(user_id=1,title="g");db.add(goal);await db.flush()
    db.add(Task(goal_id=goal.id,title="t",status="completed",completed_at=NOW-timedelta(hours=1)))
    await db.flush()
    minute,default=await study_window_minutes(db,1,NOW,"UTC")
    assert (minute,default) == (12*60+25-30,False)
    assert await study_window_minutes(db,99,NOW,"UTC") == (1140,True)


@pytest.mark.asyncio
async def test_preferences_new_user_quiet_until_onboarding_and_legacy_opt_in(db):
    from app.routers.coach import complete_proactivity_onboarding
    prefs=await get_or_create_coach_preferences(db,1)
    assert prefs["proactivity_level"] == "quiet"
    assert prefs["max_nudges_per_day"] == 0
    assert not prefs["proactivity_onboarded"]
    prefs=await complete_proactivity_onboarding(db=db,current_user=await db.get(User,1))
    assert prefs["proactivity_level"] == "medium"
    await update_coach_preferences(db,1,{"proactivity_level":"active","max_nudges_per_day":99})
    assert (await get_or_create_coach_preferences(db,1))["max_nudges_per_day"] == 5
    await update_coach_preferences(db,1,{"proactivity_level":"quiet"})
    assert (await complete_proactivity_onboarding(db=db,current_user=await db.get(User,1)))["proactivity_level"] == "quiet"
    assert (await update_coach_preferences(db,2,{"proactive_enabled":True}))["proactivity_level"] == "medium"


@pytest.mark.asyncio
async def test_schedule_no_catchup_quiet_hours_and_status(db):
    prefs={"proactive_enabled":True,"proactivity_level":"medium","time_zone":"Asia/Shanghai","max_nudges_per_day":3}
    result=await schedule_context(db,1,prefs,NOW.replace(hour=15))
    assert result["current"] is None
    assert result["next"].date() == (NOW+timedelta(days=1)).date()
    assert result["next"].hour == 4  # 12:30 local
    quiet={**prefs,"quiet_hours_start":"12:00","quiet_hours_end":"22:00"}
    assert (await schedule_context(db,1,quiet,NOW))["next"] is None
    status=await preference_status(db,1,prefs,NOW)
    assert status["today_nudge_cap"] == 3 and status["ai_model_call_cap"] == 4


@pytest.mark.asyncio
async def test_final_copy_duplicate_blocks_notification_and_counts_dismissed(db):
    now_text=NOW.isoformat()
    base={"channel":"agent_panel","proactive":{"source":"agent_runtime","concept_id":7,"window_key":"one","now":now_text,"recent_nudges":[]}}
    result=CoachSkillResult(title="提示",body="请先解释索引，再做第12题。",suggested_action={},route="/today")
    first=await create_coach_nudge(db,1,event_id=None,skill_id="custom",policy=base,result=result)
    n=await db.get(CoachNudge,first["id"]);n.status="dismissed";await db.flush()
    context=await proactive_policy_context(db,1,NOW)
    status=await preference_status(db,1,{"proactive_enabled":True,"proactivity_level":"medium","time_zone":"UTC"},NOW)
    assert status["today_nudges_sent"] == 1
    policy={**base,"proactive":{**base["proactive"],"concept_id":8,"window_key":"two","recent_nudges":context["recent_nudges"]}}
    assert await create_coach_nudge(db,1,event_id=None,skill_id="custom",policy=policy,result=result) is None
    assert policy["reason"] == "duplicate_content"
    assert (await db.scalars(sa.select(CoachNudge))).all() == [n]
    assert (await proactive_policy_context(db,2,NOW))["recent_nudges"] == []


@pytest.mark.asyncio
async def test_step9_migration_maps_missing_old_users_and_roundtrips(db):
    # Real Alembic chain on an independent SQLite file is covered by final migrations;
    # this fixture exercises the new migration with populated pre-step-9 tables.
    spec=importlib.util.spec_from_file_location("step9",Path(__file__).parents[1]/"alembic/versions/20261111_66_coach_proactivity.py")
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    engine=create_async_engine("sqlite+aiosqlite:///:memory:")
    def exercise(conn):
        conn.exec_driver_sql("PRAGMA foreign_keys=ON")
        conn.exec_driver_sql("CREATE TABLE users (id INTEGER PRIMARY KEY)")
        conn.exec_driver_sql("""CREATE TABLE coach_preferences (
          user_id INTEGER PRIMARY KEY REFERENCES users(id), enabled BOOLEAN, proactive_enabled BOOLEAN,
          desktop_notifications_enabled BOOLEAN, max_nudges_per_day INTEGER,
          min_minutes_between_nudges INTEGER, allowed_channels JSON, disabled_skill_ids JSON,
          proactive_failure_count INTEGER, proactive_next_evaluate_at DATETIME)""")
        conn.exec_driver_sql("INSERT INTO users VALUES (1),(2),(3)")
        conn.exec_driver_sql("INSERT INTO coach_preferences VALUES (1,1,0,0,8,60,'[]','[]',0,NULL),(2,1,1,0,2,60,'[]','[]',0,NULL)")
        module.op=Operations(MigrationContext.configure(conn))
        module.upgrade()
        assert conn.exec_driver_sql("SELECT user_id,proactivity_level,max_nudges_per_day,proactivity_onboarded FROM coach_preferences ORDER BY user_id").all() == [(1,"quiet",0,1),(2,"medium",2,1),(3,"quiet",0,1)]
        owner_fk=sa.inspect(conn).get_foreign_keys("coach_preferences")[0]
        assert owner_fk["options"]["ondelete"] == "CASCADE"
        conn.exec_driver_sql("DELETE FROM users WHERE id=1")
        assert conn.exec_driver_sql("SELECT COUNT(*) FROM coach_preferences WHERE user_id=1").scalar() == 0
        module.downgrade()
        assert sa.inspect(conn).get_foreign_keys("coach_preferences")[0]["options"].get("ondelete") is None
        assert "proactivity_level" not in {c["name"] for c in sa.inspect(conn).get_columns("coach_preferences")}
        module.upgrade()
    try:
        async with engine.begin() as conn:
            await conn.run_sync(exercise)
    finally:
        await engine.dispose()

@pytest.mark.parametrize('previous,blocked', [('abcdef',True),('abcdefg',False)])
def test_jaccard_threshold_is_inclusive(previous,blocked):
    assert duplicate_message('abcd', previous) is blocked


@pytest.mark.asyncio
async def test_irrelevant_feedback_survives_old_nudge_and_is_concept_scoped(db):
    from app.models.learning_event import LearningEvent
    db.add(CoachEvent(id='old-event',user_id=1,event_type='learning.priority_detected',source='agent_runtime',
        occurred_at=NOW-timedelta(days=30),payload={'concept_id':7}))
    db.add(CoachNudge(id='old-nudge',user_id=1,event_id='old-event',skill_id='learning_priority',channel='agent_panel',
        priority='low',title='old',body='old',created_at=NOW-timedelta(days=30)))
    db.add(LearningEvent(user_id=1,event_type='coach.feedback',source='coach',timestamp=NOW-timedelta(days=1),
        event_data={'nudge_id':'old-nudge','outcome':'irrelevant'}))
    await db.flush()
    context=await proactive_policy_context(db,1,NOW)
    assert context['irrelevant_feedback'][0]['concept_id'] == 7
    assert decision(coach=context)['reason'] == 'concept_irrelevant_cooldown'
    assert decision(concept=8,coach=context)['should_intervene']


@pytest.mark.asyncio
async def test_two_workers_claim_only_one_window(tmp_path,monkeypatch):
    import asyncio
    from unittest.mock import AsyncMock
    from app.services.agent_runtime_worker import AgentRuntimeWorker
    engine=create_async_engine('sqlite+aiosqlite:///'+str(tmp_path/'workers.sqlite'))
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory=async_sessionmaker(engine,expire_on_commit=False)
    async with factory() as session:
        session.add(User(id=1,username='parallel',email='parallel@eval.invalid',hashed_password='x'))
        await session.flush()
        session.add(CoachPreference(user_id=1,enabled=True,proactive_enabled=True,proactivity_level='medium'))
        await session.commit()
    cycle=AsyncMock(return_value={'reason':'no_high_value_learning_candidate','nudge':None})
    monkeypatch.setattr('app.services.agent_runtime_worker.run_proactive_learning_cycle',cycle)
    try:
        outcomes=await asyncio.gather(*(AgentRuntimeWorker(factory,poll_interval_seconds=30).run_once(now=NOW) for _ in range(2)))
        assert sum(item['scanned'] for item in outcomes) == 1
        assert sum(item['failed'] for item in outcomes) == 0
        assert cycle.await_count == 1
    finally:
        await engine.dispose()

@pytest.mark.asyncio
async def test_onboarding_claim_does_not_overwrite_a_concurrent_quiet_choice(db,monkeypatch):
    import app.routers.coach as router
    original=router.get_or_create_coach_preferences
    async def read_then_choose_quiet(session,user_id):
        stale=await original(session,user_id)
        await session.execute(sa.update(CoachPreference).where(CoachPreference.user_id==user_id).values(
            proactivity_onboarded=True,proactivity_level='quiet',proactive_enabled=False))
        return stale
    monkeypatch.setattr(router,'get_or_create_coach_preferences',read_then_choose_quiet)
    result=await router.complete_proactivity_onboarding(db=db,current_user=await db.get(User,1))
    assert result['proactivity_level'] == 'quiet'
    assert result['proactivity_onboarded'] is True
