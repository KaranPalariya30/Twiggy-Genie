"""Remote MCP server (Streamable HTTP at /mcp). Run: python -m mcp_server.server"""

import httpx
import uvicorn
from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from starlette.applications import Starlette

from mcp_server.auth import CommerceTokenVerifier
from mcp_server.commerce import Commerce
from mcp_server.config import Settings, get_settings
from mcp_server.tools import cart, orders, restaurants

INSTRUCTIONS = (
    "Order food for the authenticated user. Search, show options, edit the cart, then "
    "preview_order. Never place an order without the user's clear approval. "
    + restaurants.UNTRUSTED.strip()
)


def create_server(client: httpx.AsyncClient, settings: Settings) -> MCPServer:
    server = MCPServer(
        "twiggy-genie",
        instructions=INSTRUCTIONS,
        token_verifier=CommerceTokenVerifier(client),
        # Tokens come from the Commerce API; no OAuth discovery is advertised.
        auth=AuthSettings(issuer_url=settings.commerce_api_url, resource_server_url=None),
    )
    commerce = Commerce(client)
    restaurants.register(server, commerce)
    cart.register(server, commerce)
    orders.register(server, commerce)
    return server


def create_app(settings: Settings, client: httpx.AsyncClient | None = None) -> Starlette:
    client = client or httpx.AsyncClient(base_url=settings.commerce_api_url, timeout=15)
    extra = [h.strip() for h in settings.mcp_allowed_hosts.split(",") if h.strip()]
    local = ["127.0.0.1:*", "localhost:*"]
    return create_server(client, settings).streamable_http_app(
        transport_security=TransportSecuritySettings(
            allowed_hosts=local + extra,
            allowed_origins=["http://127.0.0.1:*", "http://localhost:*"],
        )
    )


def main() -> None:
    settings = get_settings()
    uvicorn.run(create_app(settings), host=settings.mcp_host, port=settings.mcp_port)


if __name__ == "__main__":
    main()
