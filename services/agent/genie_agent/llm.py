"""Any provider with an OpenAI-compatible /chat/completions endpoint."""

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any, Protocol

import httpx

logger = logging.getLogger(__name__)
Message = dict[str, Any]


class LLMError(Exception):
    pass


@dataclass
class LLMReply:
    message: Message  # kept exactly as received: some providers need extra fields back
    usage: dict[str, int] = field(default_factory=dict)


class LLM(Protocol):
    async def chat(self, messages: list[Message], tools: list[dict[str, Any]]) -> LLMReply: ...


class OpenAICompatibleLLM:
    RETRY_STATUSES = {429, 500, 502, 503}

    def __init__(
        self, base_url: str, api_key: str, model: str, client: httpx.AsyncClient | None = None,
        max_attempts: int = 4,
    ) -> None:
        self.url = f"{base_url.rstrip('/')}/chat/completions"
        self.model = model
        self.max_attempts = max_attempts
        self.client = client or httpx.AsyncClient(timeout=60)
        self.headers = {"Authorization": f"Bearer {api_key}"}

    async def chat(self, messages: list[Message], tools: list[dict[str, Any]]) -> LLMReply:
        body = {"model": self.model, "messages": messages, "tools": tools, "temperature": 0.2}
        for attempt in range(1, self.max_attempts + 1):
            try:
                response = await self.client.post(self.url, json=body, headers=self.headers)
            except httpx.HTTPError as error:
                if attempt == self.max_attempts:
                    raise LLMError("Could not reach the language model") from None
                logger.warning("Model unreachable (%s), retrying", type(error).__name__)
                await asyncio.sleep(5 * attempt)
                continue
            if response.status_code in self.RETRY_STATUSES and attempt < self.max_attempts:
                delay = _delay(response, attempt)
                logger.warning("Model returned %s, waiting %.0fs", response.status_code, delay)
                await asyncio.sleep(delay)
                continue
            if response.status_code == 429:
                raise LLMError("The model's rate limit is used up. Try again later.")
            if response.is_error:
                # The body describes the request problem and never contains our key.
                raise LLMError(f"Model error {response.status_code}: {response.text[:300]}")
            data = response.json()
            try:
                message = data["choices"][0]["message"]
            except (KeyError, IndexError, TypeError):
                raise LLMError("The model returned no message") from None
            return LLMReply(message=message, usage=data.get("usage") or {})
        raise LLMError("The model is unavailable")


def _delay(response: httpx.Response, attempt: int) -> float:
    try:
        return min(float(response.headers["retry-after"]), 60)
    except (KeyError, ValueError):
        return min(5 * 2 ** (attempt - 1), 60)
