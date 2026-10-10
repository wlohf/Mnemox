"""Protocol-specific AI adapters.

Provider identity (for example "grok" or "openai") is intentionally separate
from the wire protocol used to call that provider.
"""

from __future__ import annotations

from typing import Any, AsyncIterator, Dict, List, Optional

from app.ai.claude_provider import ClaudeProvider
from app.ai.gemini_provider import GeminiProvider
from app.ai.openai_provider import OpenAIProvider
from app.ai.request_params import request_with_parameter_retry
from app.ai.protocols import (
    CHAT_COMPLETIONS,
    GEMINI_GENERATE_CONTENT,
    MESSAGES,
    RESPONSES,
)


class ChatCompletionsAdapter(OpenAIProvider):
    api_protocol = CHAT_COMPLETIONS

    def supports_tool_calling(self) -> bool:
        return True

    def supports_native_web_search(self) -> bool:
        return False

    async def chat_stream_with_web_search(
        self,
        messages: List[Dict[str, Any]],
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
    ) -> AsyncIterator[str]:
        """Use Chat Completions function tools only.

        Do not probe the Responses API for a provider configured as
        Chat Completions. If function tools are unsupported, the chat router
        can cleanly fall back to application-layer search.
        """
        try:
            async for chunk in self._chat_stream_with_local_web_search(
                messages=messages,
                system_prompt=system_prompt,
                temperature=temperature,
            ):
                yield chunk
        except Exception as exc:
            if self._looks_like_tool_unsupported_error(exc):
                raise ValueError("当前 Chat Completions 端点不支持工具调用联网搜索。") from exc
            raise


class ResponsesAdapter(OpenAIProvider):
    api_protocol = RESPONSES

    def supports_tool_calling(self) -> bool:
        return True

    def supports_native_web_search(self) -> bool:
        return True

    def supports_structured_output(self) -> bool:
        # Mnemox currently keeps strict schema extraction on Chat Completions.
        # Responses structured output can be added independently later.
        return False

    def _response_text(self, response: Any) -> str:
        direct = self._get_attr_or_key(response, "output_text", None)
        if direct:
            return str(direct)

        parts: list[str] = []
        for item in self._get_attr_or_key(response, "output", []) or []:
            if self._get_attr_or_key(item, "type", None) != "message":
                continue
            for content in self._get_attr_or_key(item, "content", []) or []:
                if self._get_attr_or_key(content, "type", None) in {"output_text", "text"}:
                    text = self._get_attr_or_key(content, "text", "")
                    if text:
                        parts.append(str(text))
        return "".join(parts)

    async def chat(
        self,
        messages: List[Dict[str, Any]],
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
    ) -> str:
        self.clear_last_usage()
        async def _send(params):
            return await self.client.responses.create(
                model=self.model, input=self._responses_input(messages),
                instructions=self._responses_instructions(system_prompt), **params,
            )
        response = await request_with_parameter_retry(
            RESPONSES, self.model, self.base_url, temperature, self.max_output_tokens, _send,
        )
        self._observe_response_event({"type": "", "response": response})
        usage = self._get_attr_or_key(response, "usage", {}) or {}
        self.record_last_usage(
            input_tokens=self._get_attr_or_key(usage, "input_tokens", 0),
            output_tokens=self._get_attr_or_key(usage, "output_tokens", 0),
            total_tokens=self._get_attr_or_key(usage, "total_tokens", 0),
        )
        return self._response_text(response)

    async def chat_stream(
        self,
        messages: List[Dict[str, Any]],
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
    ) -> AsyncIterator[str]:
        async for chunk in self._stream_responses_content(
            input_items=self._responses_input(messages),
            instructions=system_prompt,
            temperature=temperature,
        ):
            yield chunk

    async def chat_stream_with_web_search(
        self,
        messages: List[Dict[str, Any]],
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
    ) -> AsyncIterator[str]:
        """Stay on the Responses protocol; never silently switch protocols."""
        try:
            async for chunk in self._stream_responses_hosted_web_search(
                messages=messages,
                system_prompt=system_prompt,
                temperature=temperature,
            ):
                yield chunk
            return
        except Exception as exc:
            if not (
                self._looks_like_responses_unsupported_error(exc)
                or self._looks_like_tool_unsupported_error(exc)
            ):
                raise

        try:
            async for chunk in self._chat_stream_with_responses_local_web_search(
                messages=messages,
                system_prompt=system_prompt,
                temperature=temperature,
            ):
                yield chunk
            return
        except Exception as exc:
            if (
                self._looks_like_responses_unsupported_error(exc)
                or self._looks_like_tool_unsupported_error(exc)
            ):
                raise ValueError("当前 Responses 端点不支持工具调用联网搜索。") from exc
            raise


class MessagesAdapter(ClaudeProvider):
    api_protocol = MESSAGES

    def supports_tool_calling(self) -> bool:
        # Native Messages tool_use is intentionally not claimed until the
        # unified Mnemox tool loop is wired to this adapter.
        return False

    def supports_native_web_search(self) -> bool:
        return False


class GeminiGenerateContentAdapter(GeminiProvider):
    api_protocol = GEMINI_GENERATE_CONTENT

    def supports_tool_calling(self) -> bool:
        return False

    def supports_native_web_search(self) -> bool:
        return False
