"""The only way this server reaches data: the Commerce API, as the calling user."""

from typing import Any

import httpx
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.mcpserver.exceptions import ToolError


class CommerceError(ToolError):
    def __init__(self, code: str, message: str, extra: dict[str, Any] | None = None) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.extra = extra or {}


def _error(response: httpx.Response) -> CommerceError:
    try:
        detail = response.json()["detail"]
    except (ValueError, KeyError, TypeError):
        detail = None
    if isinstance(detail, dict):
        return CommerceError(detail.get("code", "error"), detail.get("message", ""), detail)
    if isinstance(detail, list):
        detail = "; ".join(str(item.get("msg", "invalid input")) for item in detail)
    return CommerceError(f"http_{response.status_code}", str(detail or "Request failed"))


class Commerce:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self.client = client

    async def request(self, method: str, path: str, **kwargs: Any) -> Any:
        access = get_access_token()
        if access is None:  # the transport rejects this earlier; never call anonymously
            raise CommerceError("unauthenticated", "Missing bearer token")
        try:
            response = await self.client.request(
                method, path, headers={"Authorization": f"Bearer {access.token}"}, **kwargs
            )
        except httpx.HTTPError:
            raise CommerceError("unavailable", "Commerce API is unreachable") from None
        if response.is_error:
            raise _error(response)
        return response.json()
