"""All three services on one port, for hosting: python -m deploy.gateway"""

import os

import uvicorn

PORT = int(os.environ.get("PORT", "8000"))
os.environ["COMMERCE_API_URL"] = f"http://127.0.0.1:{PORT}"
os.environ["MCP_URL"] = f"http://127.0.0.1:{PORT}/mcp"
if host := os.environ.get("RENDER_EXTERNAL_HOSTNAME"):
    os.environ.setdefault("MCP_ALLOWED_HOSTS", host)

from commerce_api.main import app as commerce  # noqa: E402
from genie_agent.config import get_settings as agent_settings  # noqa: E402
from genie_agent.llm import OpenAICompatibleLLM  # noqa: E402
from genie_agent.server import create_app as create_agent  # noqa: E402
from mcp_server.config import get_settings as mcp_settings  # noqa: E402
from mcp_server.server import create_app as create_mcp  # noqa: E402

settings = agent_settings()
llm = OpenAICompatibleLLM(
    settings.llm_base_url, settings.llm_api_key.get_secret_value(), settings.llm_model
)
agent = create_agent(llm, settings)
mcp = create_mcp(mcp_settings())


async def app(scope, receive, send):
    if scope["type"] == "lifespan":  # the MCP session manager needs this
        await receive()
        async with mcp.router.lifespan_context(mcp):
            await send({"type": "lifespan.startup.complete"})
            await receive()
        await send({"type": "lifespan.shutdown.complete"})
        return
    path = scope["path"]
    if path.startswith("/mcp"):
        target = mcp
    elif path.startswith(("/api/chat", "/api/approvals")):
        target = agent
    else:
        target = commerce
    await target(scope, receive, send)


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=PORT)
