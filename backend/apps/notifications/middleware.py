from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.middleware import BaseMiddleware
from django.contrib.auth.models import AnonymousUser
from django.core.cache import cache
from rest_framework_simplejwt.tokens import AccessToken

from apps.accounts.models import User


@database_sync_to_async
def _get_user_from_ticket(ticket: str):
    key = f"ws_ticket:{ticket}"
    user_id = cache.get(key)
    if not user_id:
        return AnonymousUser()
    cache.delete(key)
    user = User.objects.filter(pk=user_id, is_active=True, is_suspended=False).first()
    return user or AnonymousUser()


@database_sync_to_async
def _get_user_from_token(token_str: str):
    try:
        token = AccessToken(token_str)
        user_id = token.get("user_id")
        user = User.objects.filter(pk=user_id, is_active=True, is_suspended=False).first()
        return user or AnonymousUser()
    except Exception:
        return AnonymousUser()


class JwtAuthMiddleware(BaseMiddleware):
    """Authenticate WebSocket connections via BFF single-use ticket, cookie, or JWT."""

    async def __call__(self, scope, receive, send):
        query_string = scope.get("query_string", b"").decode("utf-8")
        params = parse_qs(query_string)
        headers = dict(scope.get("headers", []))

        if "ticket" in params and params["ticket"]:
            scope["user"] = await _get_user_from_ticket(params["ticket"][0])
            return await super().__call__(scope, receive, send)

        token = None
        if "token" in params and params["token"]:
            token = params["token"][0]
        else:
            auth_header = headers.get(b"authorization", b"").decode("utf-8")
            if auth_header.startswith("Bearer "):
                token = auth_header.split(" ", 1)[1].strip()
            else:
                cookie_header = headers.get(b"cookie", b"").decode("utf-8")
                for part in cookie_header.split(";"):
                    name, _, val = part.strip().partition("=")
                    if name == "civicpulse_access" and val:
                        token = val
                        break

        scope["user"] = await _get_user_from_token(token) if token else AnonymousUser()
        return await super().__call__(scope, receive, send)
