"""Handlers for coach read tools. All database queries use owner-scoped sessions."""
from __future__ import annotations
import json
from typing import Any

from app.services.tool_registry import COACH_READ_TOOLS


async def execute_coach_read_tool(user_id: int, name: str, args: dict[str, Any],
                                  *, search_settings: dict | None = None) -> Any:
    if user_id <= 0 or name not in COACH_READ_TOOLS:
        raise ValueError('unsupported_tool')
    if name == 'web_search':
        if not (search_settings or {}).get('coach_web_search_enabled', True):
            raise ValueError('web_search_disabled')
        from app.services.web_search import search_web
        cfg = search_settings or {}
        results = await search_web(args['query'], limit=args.get('limit', 5),
                                   settings={**cfg, 'enabled': bool(cfg.get('tavily_api_key')),
                                             'fallback_enabled': cfg.get('fallback_enabled', True)})
        return {'query': args['query'], 'results': [
            {'title': item.title, 'url': item.url, 'snippet': item.snippet,
             'source_provider': item.source_provider} for item in results]}
    # The existing Kernel executor enforces the same ToolSpec argument model and
    # owner restrictions. A dedicated session per call allows four safe parallel
    # tool reads without concurrent access to a single AsyncSession.
    from app.agents.agent_kernel import _execute_tool
    from app.database import async_session_maker
    async with async_session_maker() as db:
        return await _execute_tool(db, user_id, name, args)
