"""Transactional persistence of model capabilities, keyed by URL hash + model."""
from __future__ import annotations

import json
from typing import Any
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.model_profile import resolve_profile, ModelProfile
from app.models.ai_model_capability import AIModelCapability

CAPABILITY_FIELDS = ('context_window', 'max_output', 'supports_tools',
                     'supports_parallel_tools', 'supports_images', 'thinking', 'prompt_cache')


def _identity(base_url: str, model: str) -> tuple[str, str]:
    from hashlib import sha256
    return (sha256(base_url.strip().lower().rstrip('/').encode()).hexdigest(), model)


async def get_learned(db: AsyncSession, base_url: str, model: str) -> dict[str, Any]:
    row = await db.get(AIModelCapability, _identity(base_url, model))
    if row is None:
        return {}
    return {key: getattr(row, key) for key in CAPABILITY_FIELDS if getattr(row, key) is not None}


async def read_profile(db: AsyncSession, base_url: str, model: str, *,
                       user: dict[str, Any] | None = None,
                       vendor: dict[str, Any] | None = None) -> ModelProfile:
    return resolve_profile(base_url, model, user=user, vendor=vendor,
                           learned=await get_learned(db, base_url, model))


async def persist_observations(db: AsyncSession, base_url: str, model: str,
                               observations: dict[str, Any], *,
                               source: str = 'learned') -> None:
    """Update verified observations only. Caller owns transaction/commit."""
    identity = _identity(base_url, model)
    row = await db.get(AIModelCapability, identity)
    if row is None:
        row = AIModelCapability(base_url_hash=identity[0], model=identity[1])
        db.add(row)
    for key, value in observations.items():
        if key not in CAPABILITY_FIELDS:
            raise ValueError(f'Unknown model capability: {key}')
        if key in ('context_window', 'max_output') and (not isinstance(value, int) or isinstance(value, bool) or value <= 0):
            raise ValueError(f'Invalid capability limit: {key}')
        if key in ('supports_tools', 'supports_parallel_tools', 'supports_images', 'thinking') and not isinstance(value, bool):
            raise ValueError(f'Invalid boolean capability: {key}')
        if key == 'prompt_cache' and value not in ('anthropic', 'auto', 'none'):
            raise ValueError('Invalid prompt_cache')
        setattr(row, key, value)
    sources = json.loads(row.sources or '{}')
    sources.update({key: source for key in observations})
    row.sources = json.dumps(sources, sort_keys=True)
    await db.flush()


async def remember_unsupported_parameter(db: AsyncSession, base_url: str,
                                          model: str, parameter: str) -> None:
    """Retain rejection across process restarts without exposing credentials."""
    identity = _identity(base_url, model)
    row = await db.get(AIModelCapability, identity)
    if row is None:
        row = AIModelCapability(base_url_hash=identity[0], model=identity[1])
        db.add(row)
    parameters = set(json.loads(row.unsupported_parameters or '[]'))
    if parameter not in ('store', 'include', 'temperature', 'top_p', 'top_k',
                         'max_tokens', 'max_completion_tokens', 'max_output_tokens'):
        raise ValueError('Unsupported learnable parameter')
    parameters.add(parameter)
    row.unsupported_parameters = json.dumps(sorted(parameters))
    await db.flush()


def classify_capability_error(exc: Exception) -> dict[str, Any]:
    """Extract only numeric limits actually stated by an upstream 400 error.

    Ambiguous errors return no observation rather than poisoning the profile.
    This is intentionally side-effect free so callers can safely test it.
    """
    import re
    response = getattr(exc, 'response', None)
    status = getattr(exc, 'status_code', None) or getattr(response, 'status_code', None)
    if status != 400:
        return {}
    detail = str(exc)
    if response is not None:
        try:
            value = response.json()
            item = value.get('error', value) if isinstance(value, dict) else value
            detail = str(item.get('message', '')) if isinstance(item, dict) else str(item)
        except (ValueError, TypeError, AttributeError):
            pass
    lower = detail.lower()
    digits = r'([1-9][0-9,]{2,8})'
    # Numbers must be explicitly called a maximum/supported window, not merely
    # the invalid requested value printed in the error message.
    maximum = re.search(r'(?:max(?:imum)?|limit|supports?\s+up\s+to|up\s+to)\s*(?:of\s+)?' + digits, lower)
    if not maximum:
        maximum = re.search(r'(?:max(?:imum)?\s+(?:is|allowed|supported)\s*[:=]?\s*)' + digits, lower)
    if not maximum:
        return {}
    limit = int(maximum.group(1).replace(',', ''))
    if not 512 <= limit <= 2_000_000:
        return {}
    if any(mark in lower for mark in ('max_output_tokens', 'max_completion_tokens', 'max_tokens', 'output tokens', 'completion tokens')):
        return {'max_output': limit}
    if any(mark in lower for mark in ('context window', 'context length', 'context_length', 'input tokens')):
        return {'context_window': limit}
    return {}


async def persist_error_observation(db: AsyncSession, base_url: str, model: str,
                                    exc: Exception) -> dict[str, Any]:
    observation = classify_capability_error(exc)
    if observation:
        await persist_observations(db, base_url, model, observation)
    return observation
