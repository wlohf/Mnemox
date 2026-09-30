import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from app.ai.factory import AIProviderFactory
from app.ai.protocol_adapters import (
    ChatCompletionsAdapter,
    GeminiGenerateContentAdapter,
    MessagesAdapter,
    ResponsesAdapter,
)
from app.ai.protocols import (
    CHAT_COMPLETIONS,
    GEMINI_GENERATE_CONTENT,
    MESSAGES,
    RESPONSES,
)


class ProviderProtocolAdapterTests(unittest.IsolatedAsyncioTestCase):
    def test_factory_selects_adapter_by_protocol_not_provider_name(self):
        common = dict(
            provider_name="anything",
            api_key="test",
            model="model-a",
            base_url="https://proxy.example/v1",
        )
        chat = AIProviderFactory.create_provider_from_settings(
            **common, api_protocol=CHAT_COMPLETIONS
        )
        responses = AIProviderFactory.create_provider_from_settings(
            **common, api_protocol=RESPONSES
        )
        messages = AIProviderFactory.create_provider_from_settings(
            **common, api_protocol=MESSAGES
        )

        self.assertIsInstance(chat, ChatCompletionsAdapter)
        self.assertIsInstance(responses, ResponsesAdapter)
        self.assertIsInstance(messages, MessagesAdapter)
        self.assertEqual(chat.api_protocol, CHAT_COMPLETIONS)
        self.assertEqual(responses.api_protocol, RESPONSES)
        self.assertEqual(messages.api_protocol, MESSAGES)

    def test_gemini_protocol_selects_gemini_adapter(self):
        provider = AIProviderFactory.create_provider_from_settings(
            provider_name="custom-gemini",
            api_key="test",
            model="gemini-test",
            api_protocol=GEMINI_GENERATE_CONTENT,
        )
        self.assertIsInstance(provider, GeminiGenerateContentAdapter)
        self.assertEqual(provider.api_protocol, GEMINI_GENERATE_CONTENT)

    async def test_responses_adapter_uses_responses_for_plain_chat(self):
        provider = AIProviderFactory.create_provider_from_settings(
            provider_name="openai-responses",
            api_key="test",
            model="gpt-test",
            base_url="https://api.openai.com/v1",
            api_protocol=RESPONSES,
        )
        response = SimpleNamespace(
            output_text="ok",
            usage=SimpleNamespace(input_tokens=3, output_tokens=1, total_tokens=4),
        )
        provider.client.responses.create = AsyncMock(return_value=response)

        text = await provider.chat(
            messages=[{"role": "user", "content": "hi"}],
            temperature=0.0,
        )

        self.assertEqual(text, "ok")
        provider.client.responses.create.assert_awaited_once()
        self.assertEqual(provider.client.responses.create.await_args.kwargs["model"], "gpt-test")

    def test_capabilities_are_adapter_specific(self):
        chat = AIProviderFactory.create_provider_from_settings(
            provider_name="relay",
            api_key="test",
            model="model-a",
            base_url="https://relay.example/v1",
            api_protocol=CHAT_COMPLETIONS,
        )
        responses = AIProviderFactory.create_provider_from_settings(
            provider_name="relay",
            api_key="test",
            model="model-a",
            base_url="https://relay.example/v1",
            api_protocol=RESPONSES,
        )
        messages = AIProviderFactory.create_provider_from_settings(
            provider_name="relay",
            api_key="test",
            model="claude-test",
            base_url="https://relay.example",
            api_protocol=MESSAGES,
        )

        self.assertTrue(chat.capabilities()["tool_calling"])
        self.assertFalse(chat.capabilities()["native_web_search"])
        self.assertTrue(responses.capabilities()["tool_calling"])
        self.assertTrue(responses.capabilities()["native_web_search"])
        self.assertFalse(messages.capabilities()["tool_calling"])


if __name__ == "__main__":
    unittest.main()
