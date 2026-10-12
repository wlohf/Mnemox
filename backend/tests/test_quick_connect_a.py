import unittest
import pytest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from app.database import Base
import app.models
from app.models.user import User
from app.models.ai_settings import AIProviderSetting
from app.models.ai_routing import AIRoutingSetting
from app.routers.ai_settings import QuickConnectRequest, quick_connect_provider
from app.ai.quick_connect import detect_candidate, choose_chat_model
from app.utils.provider_credentials import user_provider_key


class QuickConnectTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine=create_async_engine('sqlite+aiosqlite:///:memory:')
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        self.sessions=async_sessionmaker(self.engine, expire_on_commit=False)
        self.db=self.sessions()
        self.user=User(username='quick-setup', email='quick@example.test',hashed_password='not-used')
        self.db.add(self.user)
        await self.db.commit()
        self.db.add(AIRoutingSetting(user_id=self.user.id, scenario='chat_main',provider_name=None,model=None))
        await self.db.commit()

    async def asyncTearDown(self):
        await self.db.close()
        await self.engine.dispose()

    async def test_save_only_after_success_and_never_echo_key(self):
        key='sk-ant-this-is-only-a-test-key'
        fake=SimpleNamespace(chat=AsyncMock(return_value='ok'))
        with patch('app.routers.ai_settings.validate_ai_provider_url', new=AsyncMock(return_value='https://api.anthropic.com')), \
             patch('app.routers.ai_settings._fetch_model_catalog', new=AsyncMock(return_value=['claude-sonnet-5-5','embeddings-only'])), \
             patch('app.ai.factory.AIProviderFactory.create_provider_from_settings', return_value=fake):
            result=await quick_connect_provider(QuickConnectRequest(api_key=key), self.db, self.user)
        assert result.model == 'claude-sonnet-5-5'
        assert result.api_protocol == 'messages'
        assert key not in result.model_dump_json()
        provider=(await self.db.scalars(select(AIProviderSetting).where(AIProviderSetting.provider_name==result.provider_name))).one()
        assert provider.is_active and provider.credential_source == 'user'
        assert key not in provider.api_key
        assert user_provider_key(provider) == key
        route=(await self.db.scalars(select(AIRoutingSetting).where(AIRoutingSetting.scenario=='chat_main'))).one()
        assert route.provider_name == result.provider_name

    async def test_failed_probe_never_saves_provider_or_key(self):
        fake=SimpleNamespace(chat=AsyncMock(side_effect=RuntimeError('upstream failed')))
        with patch('app.routers.ai_settings.validate_ai_provider_url', new=AsyncMock(return_value='https://api.anthropic.com')), \
             patch('app.routers.ai_settings._fetch_model_catalog', new=AsyncMock(return_value=['claude-sonnet-5-5'])), \
             patch('app.ai.factory.AIProviderFactory.create_provider_from_settings', return_value=fake):
            with self.assertRaises(Exception) as context:
                await quick_connect_provider(QuickConnectRequest(api_key='sk-ant-invalid'), self.db, self.user)
            assert context.exception.status_code == 400
        assert (await self.db.scalars(select(AIProviderSetting))).all() == []

    async def test_unknown_key_not_sent_to_any_remote_provider(self):
        assert detect_candidate('sk-a-totally-unknown-provider') is None
        assert choose_chat_model(['embedding-3', 'whisper', 'deepseek-chat']) == 'deepseek-chat'
        with patch('app.routers.ai_settings._fetch_model_catalog', new=AsyncMock()) as fetch:
            with self.assertRaises(Exception) as context:
                await quick_connect_provider(QuickConnectRequest(api_key='sk-unknown'), self.db, self.user)
            assert context.exception.status_code == 400
            fetch.assert_not_awaited()


@pytest.mark.asyncio
async def test_unknown_key_prefix_cannot_trigger_remote_discovery():
    from app.ai.quick_connect import detect_candidate
    assert detect_candidate('sk-some-other-vendor') is None
    assert detect_candidate('sk-some-other-vendor', provider_hint='deepseek').name == 'deepseek'
