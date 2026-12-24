"""Bearer-token authentication: a token is valid if the Commerce API accepts it."""

import logging

import httpx
from mcp.server.auth.provider import AccessToken, TokenVerifier

logger = logging.getLogger(__name__)


class CommerceTokenVerifier(TokenVerifier):
    def __init__(self, client: httpx.AsyncClient) -> None:
        self.client = client

    async def verify_token(self, token: str) -> AccessToken | None:
        try:
            response = await self.client.get(
                "/api/me", headers={"Authorization": f"Bearer {token}"}
            )
        except httpx.HTTPError:
            logger.warning("Commerce API unreachable while checking a token")
            return None
        if response.status_code != 200:
            return None
        # `subject` ties an MCP session to one user, so it cannot be reused by another.
        return AccessToken(
            token=token, client_id="twiggy", scopes=[], subject=response.json()["email"]
        )
