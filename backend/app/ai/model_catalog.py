"""Conservative defaults for verified model families; unknown relays remain unknown."""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class CatalogEntry:
    pattern: str
    context_window: int
    max_output: int
    prompt_cache: str = 'auto'
    thinking: bool = False


# Keep rules narrow: model IDs and limits vary across relay vendors.
# Sources: official Claude model overview and OpenAI GPT-5 model docs.
CATALOG = (
    # https://platform.claude.com/docs/en/build-with-claude/context-windows
    CatalogEntry(r'(?i)(?:^|[/])claude-(?:fable|mythos|opus|sonnet|haiku)-5(?:[.-]\d+)*(?:$|[-.])', 1_000_000, 128_000, 'anthropic', True),
    CatalogEntry(r'(?i)(?:^|[/])claude-(?:opus|sonnet)-4[.-](?:6|7|8)(?:[.-]|$)', 1_000_000, 128_000, 'anthropic', True),
    CatalogEntry(r'(?i)(?:^|[/])claude-(?:opus|sonnet)-4[.-]5(?:[.-]|$)', 200_000, 64_000, 'anthropic', True),
    CatalogEntry(r'(?i)(?:^|[/])claude-haiku-4[.-]5(?:[.-]|$)', 200_000, 64_000, 'anthropic', True),
    # https://platform.openai.com/docs/models/gpt-5
    CatalogEntry(r'(?i)(?:^|[/])gpt-5(?:[.-]|$)', 400_000, 128_000, 'auto', True),
)


def lookup_model(model: str) -> CatalogEntry | None:
    for entry in CATALOG:
        if re.search(entry.pattern, model.strip()):
            return entry
    return None


def parse_vendor_capabilities(items: list[dict]) -> dict[str, dict[str, int]]:
    """Extract model-size observations explicitly supplied by /models.

    The vendor/relay response remains advisory and never overrides a user
    preference except for the hard known upper bound during budgeting.
    """
    parsed: dict[str, dict[str, int]] = {}
    for item in items:
        if not isinstance(item, dict):
            continue
        model_id = str(item.get('id') or item.get('name') or '').strip()
        if not model_id:
            continue
        provider = item.get('top_provider') or {}
        if not isinstance(provider, dict):
            provider = {}
        observed = {}
        for key, candidates in (
            ('context_window', (item.get('context_length'), item.get('context_window'),
                                item.get('input_token_limit'), provider.get('context_length'))),
            ('max_output', (item.get('max_output_tokens'), item.get('output_token_limit'),
                            provider.get('max_completion_tokens'))),
        ):
            for value in candidates:
                if isinstance(value, int) and not isinstance(value, bool) and 512 <= value <= 2_000_000:
                    observed[key] = value
                    break
        if observed:
            parsed[model_id] = observed
    return parsed
