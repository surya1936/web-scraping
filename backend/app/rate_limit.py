from slowapi import Limiter
from slowapi.util import get_remote_address
from starlette.requests import Request

from app.config import get_settings

settings = get_settings()


def rate_limit_key(request: Request) -> str:
    """One product's traffic shouldn't be able to exhaust another's quota.
    require_api_key (a router-level dependency, resolved before the route
    handler this decorates runs) sets request.state.client_name; fall back
    to the caller's IP only when auth is disabled (no clients configured)."""
    client_name = getattr(request.state, "client_name", None)
    if client_name:
        return f"client:{client_name}"
    return get_remote_address(request)


limiter = Limiter(key_func=rate_limit_key, storage_uri=settings.REDIS_URL)
