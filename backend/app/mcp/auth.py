"""Existing bearer JWT auth, plus an explicitly unsafe development-only mode.

This adapter is not an OAuth authorization server or discovery implementation.
"""
from fastapi import HTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.auth import get_user_from_token
from app.models.user import User


async def validate_development_identity(config, session_factory):
    # Revalidate here as well as in Settings, including programmatically-built configs.
    config.validate_mcp_settings()
    if config.MCP_DEV_NO_AUTH:
        async with session_factory() as db:
            user = await db.get(User, config.MCP_DEV_USER_ID)
            if user is None or not user.is_active:
                raise ValueError("MCP_DEV_USER_ID must identify an existing active user")


class MCPIdentityMiddleware:
    def __init__(self, app, *, config, session_factory):
        self.app, self.config, self.session_factory = app, config, session_factory

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        request = Request(scope)
        try:
            async with self.session_factory() as db:
                if self.config.MCP_DEV_NO_AUTH:
                    self.config.validate_mcp_settings()
                    user = await db.get(User, self.config.MCP_DEV_USER_ID)
                    if user is None or not user.is_active:
                        raise HTTPException(401, "Development MCP user is unavailable")
                else:
                    authorization = request.headers.get("authorization", "")
                    scheme, _, token = authorization.partition(" ")
                    if scheme.lower() != "bearer" or not token.strip():
                        raise HTTPException(401, "Bearer token required")
                    user = await get_user_from_token(token.strip(), db)
                user_id = int(user.id)
                expected = request.headers.get("X-Mnemox-User-Id")
                if expected is not None and expected != str(user_id):
                    raise HTTPException(409, "Session user mismatch")
        except (HTTPException, ValueError, TypeError) as exc:
            status = exc.status_code if isinstance(exc, HTTPException) else 401
            await JSONResponse({"detail": "MCP authentication failed"}, status_code=status,
                headers={"WWW-Authenticate": "Bearer"})(scope, receive, send)
            return
        # The SDK forwards the HTTP Request with each stateless tool call.
        scope.setdefault("state", {})["mcp_user_id"] = user_id
        await self.app(scope, receive, send)
