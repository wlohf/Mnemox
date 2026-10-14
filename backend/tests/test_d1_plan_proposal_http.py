"""D1 multi-chapter proposal HTTP gates: preview is not a write, confirm is exact and once."""
import tempfile
import unittest
import uuid
from datetime import timedelta
from pathlib import Path

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from app.auth import create_access_token
from app.database import Base, get_db
from app.main import app
from app.models.goal import Goal, Task
from app.models.material import Chapter, Material
from app.models.study_plan_proposal import StudyPlanProposal
from app.models.user import User
from app.services.study_plan_proposals import create_material_proposal
from app.utils.utc import utc_now_db


class PlanProposalHttpTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.engine = create_async_engine(f"sqlite+aiosqlite:///{Path(self.temp.name)/'d1.db'}")
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.factory = async_sessionmaker(self.engine,expire_on_commit=False)
        factory = self.factory

        async def override():
            async with factory() as db:
                try:
                    yield db
                    await db.commit()
                except Exception:
                    await db.rollback()
                    raise
        app.dependency_overrides[get_db] = override
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://test')
        async with self.factory.begin() as db:
            a=User(username='plan_owner',email='plan-owner@test.invalid',hashed_password='hash',locale='zh-CN')
            b=User(username='plan_other',email='plan-other@test.invalid',hashed_password='hash',locale='zh-CN')
            db.add_all([a,b]); await db.flush()
            self.user,self.other = a.id,b.id
            ma=Material(user_id=a.id,title='3 chapters',content='# A\nAlpha\n# B\nBeta\n# C\nGamma',content_status='extracted')
            db.add(ma); await db.flush()
            self.material_id=ma.id
            db.add_all([
                Chapter(material_id=ma.id,title=title,order_index=i,
                        source_start=i*10,source_end=(i+1)*10)
                for i,title in enumerate(['A','B','C'])
            ])
        self.headers=self.auth(self.user)

    def auth(self,uid):
        return {'Authorization':'Bearer '+create_access_token({'sub':str(uid),'token_version':0})}

    async def asyncTearDown(self):
        await self.client.aclose()
        app.dependency_overrides.pop(get_db,None)
        await self.engine.dispose()
        self.temp.cleanup()

    async def create(self):
        async with self.factory.begin() as db:
            status,row,_ = await create_material_proposal(db,self.user,self.material_id)
            return status,row.id if row else None

    async def counts(self):
        async with self.factory() as db:
            return (int(await db.scalar(select(func.count(Goal.id)))),
                    int(await db.scalar(select(func.count(Task.id)))))

    async def preview(self, proposal_id, **args):
        info=await self.client.get(f'/api/plan-proposals/{proposal_id}',headers=self.headers)
        assert info.status_code==200,info.text
        return await self.client.post(f'/api/plan-proposals/{proposal_id}/preview',
            json={'revision':info.json()['revision'],'option_key':'steady',
                  'adjustments':args},headers=self.headers)

    async def test_preview_then_confirm_creates_only_visible_tasks_once(self):
        status,pid=await self.create()
        self.assertEqual(status,'pending')
        self.assertEqual(await self.counts(),(0,0))
        read=await self.client.get(f'/api/plan-proposals/{pid}',headers=self.headers)
        self.assertEqual(read.status_code,200,read.text)
        self.assertGreaterEqual(len(read.json()["payload"]["options"]),2)
        self.assertEqual(read.json()['payload']['chapters'][0]['estimate'],None)
        preview=await self.preview(pid,weekdays=[1,3],per_session=2)
        self.assertEqual(preview.status_code,200,preview.text)
        body=preview.json()
        self.assertEqual(len(body['tasks']),3)
        self.assertEqual({__import__('datetime').date.fromisoformat(t['planned_date']).weekday()
                          for t in body['tasks']},{1,3} if body['sessions']>1 else {1})
        self.assertEqual(await self.counts(),(0,0))
        key=str(uuid.uuid4())
        route=f'/api/plan-proposals/{pid}/confirm'
        payload={'revision':body['revision'],'preview_hash':body['preview_hash']}
        conf=await self.client.post(route,json=payload,headers={**self.headers,'Idempotency-Key':key})
        self.assertEqual(conf.status_code,200,conf.text)
        self.assertEqual([t['planned_date'] for t in conf.json()['tasks']],
                         [t['planned_date'] for t in body['tasks']])
        self.assertEqual(await self.counts(),(1,3))
        again=await self.client.post(route,json=payload,headers={**self.headers,'Idempotency-Key':key})
        self.assertEqual(again.status_code,200,again.text)
        self.assertEqual(again.json(),conf.json())
        different_key=await self.client.post(route,json=payload,headers={**self.headers,
                                                                        'Idempotency-Key':str(uuid.uuid4())})
        self.assertEqual(different_key.status_code,200,different_key.text)
        self.assertEqual(await self.counts(),(1,3))
        async with self.factory.begin() as db:
            status,_,result=await create_material_proposal(db,self.user,self.material_id)
            self.assertEqual(status,'already_planned')
            self.assertEqual(result['goal_id'],conf.json()['goal_id'])

    async def test_confirm_without_preview_or_idempotency_header_rejected(self):
        _,pid=await self.create()
        missing=await self.client.post(f'/api/plan-proposals/{pid}/confirm',
                    json={'revision':1,'preview_hash':'0'*64},headers=self.headers)
        self.assertEqual(missing.status_code,400,missing.text)
        no_preview=await self.client.post(f'/api/plan-proposals/{pid}/confirm',
                    json={'revision':1,'preview_hash':'0'*64},
                    headers={**self.headers,'Idempotency-Key':str(uuid.uuid4())})
        self.assertEqual(no_preview.status_code,409,no_preview.text)
        self.assertEqual(await self.counts(),(0,0))

    async def test_two_users_cannot_read_preview_confirm_or_dismiss_each_others_plan(self):
        _,pid=await self.create()
        headers=self.auth(self.other)
        for method,url,json_body in [
            ('GET',f'/api/plan-proposals/{pid}',None),
            ('POST',f'/api/plan-proposals/{pid}/preview',
                {'revision':1,'option_key':'steady','adjustments':{}}),
            ('POST',f'/api/plan-proposals/{pid}/dismiss',None),
            ('POST',f'/api/plan-proposals/{pid}/confirm',
                {'revision':1,'preview_hash':'0'*64}),
        ]:
            reply=await self.client.request(method,url,json=json_body,
                headers={**headers,'Idempotency-Key':str(uuid.uuid4())})
            self.assertEqual(reply.status_code,404,(method,url,reply.text))
        self.assertEqual(await self.counts(),(0,0))

    async def test_mutated_chapter_invalidates_preview_and_confirmation(self):
        _,pid=await self.create()
        preview=await self.preview(pid)
        self.assertEqual(preview.status_code,200,preview.text)
        async with self.factory.begin() as db:
            chapter=await db.scalar(select(Chapter).where(Chapter.material_id==self.material_id).limit(1))
            chapter.title='Changed heading'
        result=await self.client.post(f'/api/plan-proposals/{pid}/confirm',
                   json={'revision':preview.json()['revision'],
                         'preview_hash':preview.json()['preview_hash']},
                   headers={**self.headers,'Idempotency-Key':str(uuid.uuid4())})
        self.assertEqual(result.status_code,409,result.text)
        self.assertEqual(result.json()['detail']['code'],'PROPOSAL_STALE')
        self.assertEqual(await self.counts(),(0,0))

    async def test_get_expired_proposal_is_read_only_and_preview_rejected(self):
        _,pid=await self.create()
        async with self.factory.begin() as db:
            row=await db.get(StudyPlanProposal,pid)
            row.expires_at=utc_now_db()-timedelta(days=1)
        response=await self.client.get(f'/api/plan-proposals/{pid}',headers=self.headers)
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.json()['status'],'expired')
        async with self.factory() as db:
            self.assertEqual((await db.get(StudyPlanProposal,pid)).status,'pending')
        preview=await self.preview(pid)
        self.assertEqual(preview.status_code,409,preview.text)

    async def test_dismiss_disables_preview_and_confirm(self):
        _,pid=await self.create()
        removed=await self.client.post(f'/api/plan-proposals/{pid}/dismiss',headers=self.headers)
        self.assertEqual(removed.status_code,200,removed.text)
        self.assertEqual(removed.json()['status'],'dismissed')
        result=await self.client.post(f'/api/plan-proposals/{pid}/preview',
                   json={'revision':1,'option_key':'steady'},headers=self.headers)
        self.assertEqual(result.status_code,409,result.text)
        self.assertEqual(await self.counts(),(0,0))


if __name__=='__main__':
    unittest.main()
