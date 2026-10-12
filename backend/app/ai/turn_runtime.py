"""Owner-scoped, protocol-neutral streaming tool loop for coach chats.

This module intentionally does not mutate knowledge: all exposed tools are read
operations. S6 adds persisted, user-confirmed write drafts.
"""
from __future__ import annotations

import asyncio
import json
import time
from collections import defaultdict
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any

from app.ai.codecs.base import AssistantTurn, NormalizedEvent, ToolCallAssembler
from app.ai.protocols import CHAT_COMPLETIONS, MESSAGES, RESPONSES
from app.services.context_builder import estimate_tokens
from app.services.tool_registry import COACH_READ_TOOLS, ToolSpec, coach_tool_schema
from app.utils.prompt_safety import wrap_untrusted_context

MAX_ROUNDS = 30
TOOL_STAGE_SECONDS = 300
MAX_CONCURRENT_TOOLS = 4
MAX_RESULT_CHARS = 8000
ToolExecutor = Callable[..., Awaitable[Any]]


def _wire_messages(protocol: str, messages: list[dict], system_prompt: str) -> list[dict]:
    if protocol == MESSAGES:
        # The Messages API takes system separately and must start with a user.
        return list(messages)
    if not system_prompt:
        return list(messages)
    return [{'role': 'system' if protocol == CHAT_COMPLETIONS else 'developer',
             'content': system_prompt}, *messages]


def _estimate(messages: list[dict], system_prompt: str) -> int:
    return estimate_tokens(json.dumps(messages, ensure_ascii=False, default=str)) + estimate_tokens(system_prompt)


def _tool_tokens(tools: list[dict]) -> int:
    return estimate_tokens(json.dumps(tools, ensure_ascii=False))


async def _messages_http_stream(provider, body: dict, codec) -> AsyncIterator[NormalizedEvent]:
    """Reuse the provider's DNS-pinned no-proxy httpx client, not a new SDK."""
    assembler = ToolCallAssembler()
    thinking: dict[int, dict] = {}
    async with provider._http_client() as client:
        async with client.stream('POST', provider._messages_url(),
                                 headers=provider._headers(), json=body) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if not line.startswith('data:'):
                    continue
                payload = line[5:].strip()
                if not payload or payload == '[DONE]':
                    continue
                try:
                    event = json.loads(payload)
                except ValueError:
                    continue
                if event.get('type') == 'error':
                    raise RuntimeError('Anthropic model stream returned an error')
                idx = event.get('index')
                kind = event.get('type')
                block = event.get('content_block') or {}
                delta = event.get('delta') or {}
                if kind == 'content_block_start' and block.get('type') in ('thinking', 'redacted_thinking'):
                    thinking[idx] = dict(block)
                elif kind == 'content_block_delta' and idx in thinking:
                    if delta.get('type') == 'thinking_delta':
                        thinking[idx]['thinking'] = thinking[idx].get('thinking', '') + delta.get('thinking', '')
                    elif delta.get('type') == 'signature_delta':
                        thinking[idx]['signature'] = thinking[idx].get('signature', '') + delta.get('signature', '')
                elif kind == 'content_block_stop' and idx in thinking:
                    yield NormalizedEvent('Opaque', {'raw': thinking.pop(idx), 'index': idx})
                if kind == 'content_block_start' and block.get('type') in ('thinking', 'redacted_thinking'):
                    continue
                if kind == 'content_block_delta' and delta.get('type') in ('thinking_delta', 'signature_delta'):
                    continue
                for normalized in assembler.accept(codec.parse_event(event)):
                    yield normalized


async def provider_events(provider, codec, body: dict) -> AsyncIterator[NormalizedEvent]:
    if codec.protocol == MESSAGES:
        async for event in _messages_http_stream(provider, body, codec):
            yield event
    else:
        async for event in codec.stream(provider.client, body):
            yield event


def _assistant_turn(protocol: str, model: str, text: str, calls: list[dict],
                    opaque: list[dict]) -> AssistantTurn:
    """Keep vendor-specific reasoning and tool call identifiers in wire replay."""
    if protocol == MESSAGES:
        blocks = [o['raw'] for o in opaque if o.get('raw', {}).get('type') in ('thinking', 'redacted_thinking')]
        if text:
            blocks.append({'type': 'text', 'text': text})
        blocks += [{'type': 'tool_use', 'id': call['id'], 'name': call['name'],
                    'input': call['arguments']} for call in calls]
        return AssistantTurn(protocol, model, text=text, tool_calls=calls, opaque=opaque, raw=blocks)
    if protocol == RESPONSES:
        raw = [o['raw'] for o in opaque if o.get('raw', {}).get('type') == 'reasoning']
        if text:
            raw.append({'role': 'assistant', 'content': text})
        raw += [{'type': 'function_call', 'call_id': call['id'], 'name': call['name'],
                 'arguments': json.dumps(call['arguments'], ensure_ascii=False)}
                for call in calls]
        return AssistantTurn(protocol, model, text=text, tool_calls=calls, opaque=opaque, raw=raw)
    message = {'role': 'assistant', 'content': text or None}
    if calls:
        message['tool_calls'] = [{'id': call['id'], 'type': 'function',
                                  'function': {'name': call['name'], 'arguments':
                                               json.dumps(call['arguments'], ensure_ascii=False)}}
                                 for call in calls]
    reasoning = ''.join(str(o.get('raw', {}).get('reasoning_content', '')) for o in opaque)
    if reasoning:
        message['reasoning_content'] = reasoning
    return AssistantTurn(protocol, model, text=text, tool_calls=calls,
                         opaque=opaque, raw=[message])


def _truncate_result(value: Any, limit: int = MAX_RESULT_CHARS) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)
    if len(text) > limit:
        return text[:limit] + '\n[truncated: true; use a read_* tool to fetch more]'
    return text


def _digest_result(name: str, value: Any) -> str:
    if isinstance(value, dict):
        hits = value.get('results') or value.get('items') or value.get('associations')
        if isinstance(hits, list):
            return f'{name}: {len(hits)} 条结果'
        if value.get('error'):
            return f'{name}: 查询失败'
    return f'{name}: 已返回结果'


def _sources(value: Any) -> list[dict]:
    if not isinstance(value, dict):
        return []
    entries = value.get('results') or value.get('sources') or []
    if not isinstance(entries, list):
        return []
    return [dict(item) for item in entries[:10] if isinstance(item, dict)
            and (item.get('url') or item.get('id'))]


async def run_turn(
    *,
    provider,
    messages: list[dict],
    system_prompt: str,
    user_id: int,
    execute: ToolExecutor,
    enabled_tools: dict[str, ToolSpec] | None = None,
    max_rounds: int = MAX_ROUNDS,
    tool_stage_seconds: float = TOOL_STAGE_SECONDS,
    stream_transport=None,
    records: list[dict] | None = None,
) -> AsyncIterator[str | dict]:
    """Emit text chunks + typed UI events; no tool directly writes user records.

    stream_transport is injectable for deterministic strict-server contract tests.
    """
    if user_id <= 0:
        raise ValueError('authenticated user required')
    codec = getattr(provider, 'codec', None)
    if codec is None or codec.protocol not in (MESSAGES, RESPONSES, CHAT_COMPLETIONS):
        raise ValueError('tool codec unavailable')
    profile = provider.model_profile
    max_rounds = min(MAX_ROUNDS, max(1, int(max_rounds)))
    tool_specs = dict(COACH_READ_TOOLS if enabled_tools is None else enabled_tools)
    history = _wire_messages(codec.protocol, messages, system_prompt)
    cache: dict[str, str] = {}
    inflight: dict[str, asyncio.Task] = {}
    failures: dict[str, int] = defaultdict(int)
    failed: set[str] = set()
    records = records if records is not None else []
    started = time.monotonic()
    stop_reason: str | None = None
    round_count = 0

    async def call_tool(call: dict, round_number: int, index: int, sem: asyncio.Semaphore) -> dict:
        name, call_id = call['name'], call['id']
        spec = tool_specs.get(name)
        begin = time.monotonic()
        status = 'ok'
        args = call.get('arguments')
        try:
            if spec is None:
                raise ValueError('unsupported_tool')
            if name in failed:
                raise ValueError('tool_disabled_after_repeated_errors')
            validated = spec.validate(args, user_id=user_id)
            key = json.dumps([name, validated], ensure_ascii=False, sort_keys=True)
            if key in cache:
                content, status = cache[key], 'cached'
                value = None
            else:
                remaining = tool_stage_seconds - (time.monotonic() - started)
                if remaining <= 0:
                    raise asyncio.TimeoutError()
                if key in inflight:
                    value = await inflight[key]
                    status = 'cached'
                else:
                    async def bounded_read():
                        async with sem:
                            async def dispatch():
                                if spec.kind == 'write_draft':
                                    return await execute(name, validated, call_id=call_id)
                                return await execute(name, validated)
                            return await asyncio.wait_for(
                                dispatch(), timeout=min(remaining, spec.timeout_seconds))
                    task = asyncio.create_task(bounded_read())
                    inflight[key] = task
                    try:
                        value = await task
                    finally:
                        inflight.pop(key, None)
                content = wrap_untrusted_context(
                    f'工具 {name} 的查询结果',
                    _truncate_result(value, min(spec.result_cap, 32000)),
                    source=f'coach_tool:{name}')
                cache[key] = content
            if status == 'ok':
                failures[name] = 0
        except Exception as exc:
            status = 'error'
            value = None
            # Return a safe error class, never secrets or raw upstream exceptions.
            content = json.dumps({'error': type(exc).__name__,
                                  'message': '工具不可用或参数无效，请检查参数后重试'},
                                 ensure_ascii=False)
            failures[name] += 1
            if failures[name] >= 3:
                failed.add(name)
        record = {'call_id': call_id, 'round': round_number, 'call_index': index,
                  'tool_name': name, 'args': args if isinstance(args, dict) else {},
                  'status': status, 'result_text': content[:32000],
                  'result_digest': _digest_result(name, value) if status != 'error' else f'{name}: 查询失败',
                  'sources': _sources(value), 'duration_ms': int((time.monotonic() - begin) * 1000)}
        draft = value if spec and spec.kind == 'write_draft' and isinstance(value, dict) else None
        if draft and draft.get('id'):
            record['draft_id'] = draft['id']
        return {'id': call_id, 'name': name, 'content': content, 'record': record,
                'draft': draft if status == 'ok' else None}

    while True:
        round_count += 1
        time_limit = time.monotonic() - started >= tool_stage_seconds
        exhausted = round_count > max_rounds
        if time_limit or exhausted:
            stop_reason = 'time_budget' if time_limit else 'max_rounds'
        available = {name: spec for name, spec in tool_specs.items() if name not in failed}
        # Keep historic tool declarations on Anthropic to allow valid replay even
        # after the current step is forced to tool_choice:none.
        declarations = [coach_tool_schema(spec, codec.protocol) for spec in
                        (tool_specs.values() if codec.protocol == MESSAGES else available.values())]
        choice = 'none' if stop_reason or not available else 'auto'
        if stop_reason:
            yield {'type': 'loop_stopped', 'reason': stop_reason, 'rounds': round_count - 1}
        prompt = system_prompt
        if stop_reason:
            prompt += '\n查询已达上限，请基于已有结果回答，并说明还缺什么。'
        if codec.protocol != MESSAGES:
            if history and history[0].get('role') in ('system', 'developer'):
                history[0] = {**history[0], 'content': prompt}
        kwargs = dict(model=provider.model, messages=history, tools=declarations,
                      profile=profile, tool_choice=choice,
                      input_tokens=_estimate(history, prompt),
                      tool_tokens=_tool_tokens(declarations), temperature=0.7)
        if codec.protocol == MESSAGES:
            kwargs['system_prompt'] = prompt
        body = codec.build_request(**kwargs)
        text_parts: list[str] = []
        calls: list[dict] = []
        opaque: list[dict] = []
        transport = stream_transport(provider, codec, body) if stream_transport else provider_events(provider, codec, body)
        async for event in transport:
            if event.type == 'TextDelta':
                piece = event.data.get('text', '')
                if piece:
                    text_parts.append(piece)
                    yield piece
            elif event.type == 'ToolCallDone':
                data = event.data
                if data.get('id') and data.get('name'):
                    calls.append({'id': str(data['id']), 'name': str(data['name']),
                                  'arguments': data.get('arguments') or {}})
            elif event.type == 'Opaque':
                opaque.append(event.data)
            elif event.type == 'Usage':
                usage = event.data
                if hasattr(provider, 'record_last_usage'):
                    provider.record_last_usage(input_tokens=usage.get('input_tokens'),
                                               output_tokens=usage.get('output_tokens'))
        if not calls or stop_reason:
            break
        history.extend(codec.replay_assistant(
            _assistant_turn(codec.protocol, provider.model, ''.join(text_parts), calls, opaque),
            model=provider.model))
        sem = asyncio.Semaphore(MAX_CONCURRENT_TOOLS)
        for call in calls:
            yield {'type': 'tool_call_started', 'call_id': call['id'], 'tool': call['name'],
                   'label': tool_specs.get(call['name'], ToolSpec(
                       call['name'], '', COACH_READ_TOOLS['web_search'].arguments)).label or call['name'],
                   'preview': str(call.get('arguments', {}).get('query') or '')[:160],
                   'round': round_count}
        # Read-only tools can execute concurrently but use separate DB sessions
        # in the caller-supplied executor, never share an AsyncSession.
        responses = await asyncio.gather(*(
            call_tool(call, round_count, idx, sem) for idx, call in enumerate(calls)))
        for response in responses:
            record = response.pop('record')
            draft = response.pop('draft', None)
            records.append(record)
            yield {'type': 'tool_call_finished',
                   'call_id': record['call_id'], 'tool': record['tool_name'],
                   'status': record['status'], 'summary': record['result_digest'],
                   'sources': record['sources'], 'duration_ms': record['duration_ms']}
            if draft and draft.get('id'):
                yield {'type': 'draft_created', 'draft': draft}
        history.extend(codec.tool_results(responses))
