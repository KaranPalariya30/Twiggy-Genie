import asyncio
from contextlib import asynccontextmanager
from typing import Any

import pytest

from genie_agent import mcp_session
from genie_agent.llm import LLMError


@asynccontextmanager
async def grouping(*args: Any, **kwargs: Any):
    """Behaves like the MCP client: errors come out wrapped in a group."""
    try:
        yield None
    except Exception as error:
        raise ExceptionGroup("task group", [error]) from None


def test_errors_inside_a_connection_keep_their_type(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(mcp_session, "streamable_http_client", lambda *a, **k: None)
    monkeypatch.setattr(mcp_session, "Client", grouping)

    async def run() -> None:
        async with mcp_session.connect("http://x/mcp", "t", None):
            raise LLMError("rate limit")

    with pytest.raises(LLMError):
        asyncio.run(run())
