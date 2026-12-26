"""One MCP connection, authenticated as one user."""

from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from typing import Any

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client


@asynccontextmanager
async def connect(url: str, token: str, on_elicit: Callable[..., Any]) -> AsyncIterator[Client]:
    try:
        headers = {"Authorization": f"Bearer {token}"}
        timeout = httpx2.Timeout(15, read=300)  # a person may take a while to approve
        async with httpx2.AsyncClient(headers=headers, timeout=timeout) as http:
            transport = streamable_http_client(url, http_client=http)
            async with Client(transport, elicitation_callback=on_elicit) as client:
                yield client
    except BaseExceptionGroup as group:
        # The MCP client wraps errors in groups, which would hide an LLMError from callers.
        error: BaseException = group
        while isinstance(error, BaseExceptionGroup) and len(error.exceptions) == 1:
            error = error.exceptions[0]
        raise error from None
