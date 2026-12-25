"""The web service with a scripted model and fake tools, over real HTTP."""

import json
import socket
import threading
import time
from collections.abc import Iterator
from contextlib import asynccontextmanager
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
import uvicorn

from genie_agent.config import Settings
from genie_agent.llm import LLMReply
from genie_agent.server import create_app

AUTH = {"Authorization": "Bearer alice"}


class EchoLLM:
    """Calls place_order once per user message, then replies with the tool result."""

    async def chat(self, messages: list, tools: list) -> LLMReply:
        if messages[-1]["role"] == "tool":
            return LLMReply({"role": "assistant", "content": messages[-1]["content"]})
        function = {"name": "place_order", "arguments": "{}"}
        call = {"id": "c1", "type": "function", "function": function}
        return LLMReply({"role": "assistant", "tool_calls": [call]})


class Orders:
    def __init__(self) -> None:
        self.answers: list[str] = []

    @asynccontextmanager
    async def connect(self, token: str, ask: Any):
        orders = self

        class Tools:
            async def list_tools(self) -> Any:
                tool = SimpleNamespace(name="place_order", description="", input_schema={})
                return SimpleNamespace(tools=[tool])

            async def call_tool(self, name: str, arguments: dict) -> Any:
                result = await ask(None, SimpleNamespace(message="Total Rs 272. Place?"))
                approved = result.action == "accept" and result.content["approve"]
                orders.answers.append("placed" if approved else "refused")
                return SimpleNamespace(
                    is_error=False, structured_content={"outcome": orders.answers[-1]}, content=[]
                )

        yield Tools()


def who(request: httpx.Request) -> httpx.Response:
    name = request.headers["authorization"].removeprefix("Bearer ")
    if name not in {"alice", "bob"}:
        return httpx.Response(401)
    return httpx.Response(200, json={"email": f"{name}@example.com"})


def start(orders: Orders, approval_timeout: float = 30) -> tuple[str, uvicorn.Server, Any]:
    identity = httpx.AsyncClient(transport=httpx.MockTransport(who), base_url="http://api")
    settings = Settings(llm_base_url="x", llm_api_key="x", llm_model="x")
    app = create_app(EchoLLM(), settings, orders.connect, identity, approval_timeout)
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.02)
    return f"http://127.0.0.1:{sock.getsockname()[1]}", server, thread


@pytest.fixture
def service() -> Iterator[tuple[str, Orders]]:
    orders = Orders()
    url, server, thread = start(orders)
    yield url, orders
    server.should_exit = True
    thread.join(timeout=10)


def events(response: httpx.Response) -> Iterator[tuple[str, dict]]:
    kind = ""
    for line in response.iter_lines():
        if line.startswith("event: "):
            kind = line[7:]
        elif line.startswith("data: "):
            yield kind, json.loads(line[6:])


def chat(url: str, headers: dict = AUTH) -> Any:
    return httpx.stream(
        "POST", f"{url}/api/chat", json={"message": "order"}, headers=headers, timeout=10
    )


def answer(url: str, approval_id: str, approve: bool, headers: dict = AUTH) -> int:
    response = httpx.post(
        f"{url}/api/approvals/{approval_id}", json={"approve": approve}, headers=headers
    )
    return response.status_code


@pytest.mark.parametrize(("approve", "outcome"), [(True, "placed"), (False, "refused")])
def test_the_button_decides(service: tuple, approve: bool, outcome: str) -> None:
    url, orders = service
    seen = []
    with chat(url) as response:
        for kind, data in events(response):
            seen.append(kind)
            if kind == "approval_required":
                assert answer(url, data["approval_id"], approve) == 204
                assert answer(url, data["approval_id"], True) == 404  # single use

    assert seen == ["tool_start", "approval_required", "tool_end", "reply", "done"]
    assert orders.answers == [outcome]


def test_another_user_cannot_approve_and_one_turn_at_a_time(service: tuple) -> None:
    url, orders = service
    with chat(url) as response:
        for kind, data in events(response):
            if kind != "approval_required":
                continue
            stranger = {"Authorization": "Bearer bob"}
            assert answer(url, data["approval_id"], True, stranger) == 404
            with chat(url) as second:
                assert second.status_code == 409
            answer(url, data["approval_id"], False)

    assert orders.answers == ["refused"]


def test_closing_the_browser_orders_nothing(service: tuple) -> None:
    url, orders = service
    with chat(url) as response:
        for kind, data in events(response):
            if kind == "approval_required":
                approval_id = data["approval_id"]
                break

    deadline = time.monotonic() + 15  # the closed stream is noticed at a heartbeat
    while time.monotonic() < deadline:
        with chat(url) as again:
            if again.status_code == 200:
                for kind, data in events(again):
                    if kind == "approval_required":
                        answer(url, data["approval_id"], False)
                break
        time.sleep(0.5)

    assert answer(url, approval_id, True) == 404
    assert "placed" not in orders.answers


def test_silence_is_not_approval() -> None:
    orders = Orders()
    url, server, thread = start(orders, approval_timeout=0.2)
    with chat(url) as response:
        list(events(response))
    server.should_exit = True
    thread.join(timeout=10)

    assert orders.answers == ["refused"]


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer mallory"}])
def test_login_is_required(service: tuple, headers: dict) -> None:
    with chat(service[0], headers) as response:
        assert response.status_code == 401
