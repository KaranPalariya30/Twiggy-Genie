import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from mcp_types import ElicitResult

Scenario = Callable[[Client], Awaitable[Any]]


class Human:
    """Stands in for the person at the prompt and records what they were shown."""

    def __init__(self, *answers: str) -> None:
        self.answers = list(answers)
        self.prompts: list[str] = []

    async def __call__(self, context: Any, params: Any) -> ElicitResult:
        self.prompts.append(params.message)
        answer = self.answers.pop(0)
        if answer in ("yes", "no"):
            return ElicitResult(action="accept", content={"approve": answer == "yes"})
        return ElicitResult(action=answer)


def run(url: str, token: str, scenario: Scenario, human: Human | None, mode: str = "auto") -> Any:
    async def main() -> Any:
        headers = {"Authorization": f"Bearer {token}"}
        async with httpx2.AsyncClient(headers=headers, timeout=15) as http:
            transport = streamable_http_client(f"{url}/mcp", http_client=http)
            async with Client(transport, elicitation_callback=human, mode=mode) as client:
                return await scenario(client)

    return asyncio.run(main())
