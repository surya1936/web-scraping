import hmac

from fastapi import Header, HTTPException, Request

from app.config import get_settings

settings = get_settings()


def require_api_key(request: Request, x_api_key: str | None = Header(default=None)) -> None:
    clients = settings.clients_by_key
    if not clients:
        # No clients configured (local/dev): auth is disabled.
        request.state.client_name = None
        return

    if x_api_key:
        # Constant-time compare against every configured key, not just a dict
        # lookup, so we don't leak timing information about which keys exist.
        for key, name in clients.items():
            if hmac.compare_digest(x_api_key, key):
                request.state.client_name = name
                return

    raise HTTPException(status_code=401, detail="Missing or invalid API key")
