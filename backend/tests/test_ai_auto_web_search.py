"""E batch: model-initiated tool calls, no eager search, SSE events and fallback."""
import json
import unittest
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch

import httpx

from app.ai.protocol_adapters import ChatCompletionsAdapter, MessagesAdapter, ResponsesAdapter
from app.ai.tool_compat import _TOOL_UNSUPPORTED
from app.services.web_search import WebSearchResult


def _chat_chunk(*, text=None, tool_calls=None):
    return NS(choices=[NS(delta=NS(content=text, tool_calls=tool_calls or []), finish_reason=None)])


class _Stream:
    def __init__(self, chunks):
        self.chunks = chunks

    def __aiter__(self):
        self.iterator = iter(self.chunks)
        return self

    async def __anext__(self):
        try:
            return next(self.iterator)
        except StopIteration:
            raise StopAsyncIteration


class _ResponsesStream(_Stream):
    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return False


class _ResponsesEndpoint:
    def __init__(self, *rounds):
        self.rounds = list(rounds)
        self.requests = []

    def stream(self, **kwargs):
        self.requests.append(kwargs)
        return _ResponsesStream(self.rounds.pop(0))


class AutoSearchTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        _TOOL_UNSUPPORTED.clear()
        self.messages = [{"role": "user", "content": "Explain Python decorators"}]
        self.results = [WebSearchResult(title="Official docs", url="https://example.org/guide", snippet="Example")]

    async def test_chat_streams_plain_answer_without_search(self):
        provider = ChatCompletionsAdapter(api_key="test", model="gpt-4o")
        provider.configure_web_search({"coach_web_search_enabled": True})
        create = AsyncMock(return_value=_Stream([_chat_chunk(text="Direct"), _chat_chunk(text=" reply")]))
        provider.client.chat.completions.create = create
        with patch("app.services.web_search.search_web", new=AsyncMock()) as search:
            chunks = [chunk async for chunk in provider.chat_stream_auto_web_search(self.messages)]
        self.assertEqual(chunks, ["Direct", " reply"])
        search.assert_not_awaited()
        self.assertEqual(create.await_count, 1)
        self.assertEqual(create.await_args.kwargs["tool_choice"], "auto")

    async def test_chat_model_tool_use_yields_sources_and_then_answer(self):
        provider = ChatCompletionsAdapter(api_key="test", model="openai/gpt-5.1",
                                          base_url="https://relay.example/v1")
        provider.configure_web_search({"coach_web_search_enabled": True, "provider": "auto", "fallback_enabled": True})
        first = _Stream([
            _chat_chunk(tool_calls=[NS(index=0, id="call-1", type="function",
                                       function=NS(name="web_search", arguments='{"query":"Python docs"}'))]),
        ])
        second = _Stream([_chat_chunk(text="Verified answer")])
        create = AsyncMock(side_effect=[first, second])
        provider.client.chat.completions.create = create
        with patch("app.services.web_search.search_web", new=AsyncMock(return_value=self.results)) as search:
            chunks = [c async for c in provider.chat_stream_auto_web_search(self.messages)]
        self.assertEqual([c for c in chunks if isinstance(c, str)], ["Verified answer"])
        self.assertEqual([c["type"] for c in chunks if isinstance(c, dict)],
                         ["web_search_notice", "web_search_results"])
        self.assertEqual(chunks[1]["results"][0]["url"], "https://example.org/guide")
        self.assertEqual(create.await_count, 2)
        self.assertEqual(create.await_args_list[0].kwargs["max_completion_tokens"], 16000)
        self.assertNotIn("temperature", create.await_args_list[0].kwargs)
        self.assertIn('"query": "Python docs"', create.await_args_list[1].kwargs["messages"][-1]["content"])
        search.assert_awaited_once()

    async def test_tool_unsupported_falls_back_and_uses_memory(self):
        provider = ChatCompletionsAdapter(api_key="test", model="relay-custom",
                                          base_url="https://relay.example/v1")
        provider.configure_web_search({"coach_web_search_enabled": True})
        create = AsyncMock(side_effect=[
            ValueError("unsupported parameter: tools"),
            _Stream([_chat_chunk(text="plain")]),
            _Stream([_chat_chunk(text="cached")]),
        ])
        provider.client.chat.completions.create = create
        first = [c async for c in provider.chat_stream_auto_web_search(self.messages)]
        second = [c async for c in provider.chat_stream_auto_web_search(self.messages)]
        self.assertEqual(first[-1], "plain")
        self.assertTrue(any(isinstance(c, dict) and c["type"] == "web_search_notice" for c in first))
        self.assertEqual(second, ["cached"])
        self.assertNotIn("tools", create.await_args_list[2].kwargs)
        self.assertEqual(create.await_count, 3)

    async def test_responses_auto_tool_does_not_force_search(self):
        provider = ResponsesAdapter(api_key="test", model="gpt-5")
        provider.configure_web_search({"coach_web_search_enabled": True})
        ep = _ResponsesEndpoint([
            NS(type="response.output_text.delta", delta="No search needed"),
            NS(type="response.completed", response=NS(status="completed")),
        ])
        provider.client.responses = ep
        with patch("app.services.web_search.search_web", new=AsyncMock()) as search:
            chunks = [c async for c in provider.chat_stream_auto_web_search(self.messages)]
        self.assertEqual(chunks, ["No search needed"])
        self.assertEqual(ep.requests[0]["tool_choice"], "auto")
        search.assert_not_awaited()

    async def test_claude_messages_tool_use_and_result(self):
        captured = []
        def handler(request):
            body = json.loads(request.content)
            captured.append(body)
            if len(captured) == 1:
                events = [
                    {"type": "content_block_start", "index": 0, "content_block": {
                        "type": "tool_use", "id": "toolu_1", "name": "web_search", "input": {}}},
                    {"type": "content_block_delta", "index": 0, "delta": {
                        "type": "input_json_delta", "partial_json": '{"query":"Claude docs"}'}},
                    {"type": "message_delta", "delta": {"stop_reason": "tool_use"}},
                ]
            else:
                events = [
                    {"type": "content_block_delta", "index": 0, "delta": {
                        "type": "text_delta", "text": "Cited text"}},
                    {"type": "message_delta", "delta": {"stop_reason": "end_turn"}},
                ]
            data = "".join("data: " + json.dumps(item) + "\n\n" for item in events)
            return httpx.Response(200, content=data)
        provider = MessagesAdapter(api_key="test", model="claude-sonnet-5")
        provider._http_client = lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler))
        provider.configure_web_search({"coach_web_search_enabled": True})
        with patch("app.services.web_search.search_web", new=AsyncMock(return_value=self.results)) as search:
            chunks = [c async for c in provider.chat_stream_auto_web_search(self.messages)]
        self.assertEqual([c for c in chunks if isinstance(c, str)], ["Cited text"])
        self.assertEqual([c["type"] for c in chunks if isinstance(c, dict)],
                         ["web_search_notice", "web_search_results"])
        self.assertEqual(len(captured), 2)
        self.assertNotIn("temperature", captured[0])
        self.assertEqual(captured[1]["messages"][-1]["content"][0]["tool_use_id"], "toolu_1")
        search.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
