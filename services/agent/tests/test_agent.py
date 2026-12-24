"""The loop with a scripted model and fake tools: no network, no quota."""

import asyncio
import json
from types import SimpleNamespace
from typing import Any

import httpx
import pytest

from genie_agent.llm import LLMError, LLMReply, OpenAICompatibleLLM
from genie_agent.orchestrator import GenieAgent, simplify_schema


def says(text: str) -> dict[str, Any]:
    return {"role": "assistant", "content": text}


def calls(name: str, arguments: str = "{}", call_id: str = "c1") -> dict[str, Any]:
    function = {"name": name, "arguments": arguments}
    return {
        "role": "assistant",
        "tool_calls": [
            {"id": call_id, "type": "function", "function": function,
             "extra_content": {"google": {"thought_signature": "sig"}}}
        ],
    }


class ScriptedLLM:
    def __init__(self, *messages: dict[str, Any]) -> None:
        self.script = list(messages)
        self.requests: list[list[dict[str, Any]]] = []

    async def chat(self, messages: list, tools: list) -> LLMReply:
        self.requests.append(list(messages))
        return LLMReply(self.script.pop(0), {"prompt_tokens": 10, "completion_tokens": 2})


class FakeTools:
    def __init__(self) -> None:
        self.called: list[str] = []

    async def list_tools(self) -> Any:
        names = ("search_restaurants", "preview_order", "place_order")
        return SimpleNamespace(
            tools=[SimpleNamespace(name=n, description="", input_schema={}) for n in names]
        )

    async def call_tool(self, name: str, arguments: dict) -> Any:
        self.called.append(name)
        return SimpleNamespace(is_error=False, structured_content={"tool": name}, content=[])


def turn(agent: GenieAgent, text: str) -> Any:
    return asyncio.run(agent.run_turn(text))


def test_runs_a_tool_and_returns_the_result_to_the_model() -> None:
    llm = ScriptedLLM(calls("search_restaurants", '{"max_price": 300}'), says("Here"))
    agent = GenieAgent(llm, FakeTools())

    result = turn(agent, "food")

    assert result.reply == "Here"
    assert result.trace[0].arguments == {"max_price": 300}
    assert (result.llm_calls, result.prompt_tokens) == (2, 20)
    sent_back = llm.requests[1]
    assert json.loads(sent_back[-1]["content"]) == {"tool": "search_restaurants"}
    signature = sent_back[-2]["tool_calls"][0]["extra_content"]["google"]["thought_signature"]
    assert signature == "sig"


def test_order_needs_a_new_user_message_after_preview() -> None:
    tools = FakeTools()
    llm = ScriptedLLM(
        calls("preview_order"), calls("place_order", call_id="c2"), says("Confirm?"),
        calls("place_order", call_id="c3"), says("Done"),
    )
    agent = GenieAgent(llm, tools)

    first = turn(agent, "order it")
    assert [step.blocked for step in first.trace] == [False, True]
    assert tools.called == ["preview_order"]

    turn(agent, "yes")
    assert tools.called == ["preview_order", "place_order"]


@pytest.mark.parametrize(
    "bad", [calls("delete_everything"), calls("search_restaurants", "not json")]
)
def test_bad_tool_calls_are_not_executed(bad: dict[str, Any]) -> None:
    tools = FakeTools()
    agent = GenieAgent(ScriptedLLM(bad, says("ok")), tools)

    result = turn(agent, "x")

    assert tools.called == [] and result.trace[0].succeeded is False


def test_loop_stops() -> None:
    llm = ScriptedLLM(*[calls("search_restaurants", call_id=str(i)) for i in range(3)])

    result = turn(GenieAgent(llm, FakeTools(), max_steps=3), "x")

    assert "could not finish" in result.reply


def test_history_is_trimmed_by_whole_turns() -> None:
    agent = GenieAgent(ScriptedLLM(says("a"), says("b"), says("c")), FakeTools())
    agent.conversation.max_turns = 2
    for text in ("one", "two", "three"):
        turn(agent, text)

    messages = agent.conversation.messages()

    assert [m["content"] for m in messages[1:]] == ["two", "b", "three", "c"]


def test_failed_turn_is_forgotten() -> None:
    class Broken:
        async def chat(self, messages: list, tools: list) -> LLMReply:
            raise LLMError("down")

    agent = GenieAgent(Broken(), FakeTools())

    with pytest.raises(LLMError):
        turn(agent, "x")
    assert len(agent.conversation.messages()) == 1  # just the system prompt


def test_schema_is_simplified_without_losing_arguments() -> None:
    schema = {
        "title": "Args",
        "properties": {
            "title": {"type": "string", "title": "Title"},
            "city": {"anyOf": [{"type": "string"}, {"type": "null"}], "default": None},
        },
    }

    assert simplify_schema(schema) == {
        "properties": {"title": {"type": "string"}, "city": {"type": "string"}}
    }


def test_rate_limit_is_retried_then_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    async def no_wait(seconds: float) -> None:
        return None

    monkeypatch.setattr(asyncio, "sleep", no_wait)
    seen: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(1)
        return httpx.Response(429)

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    llm = OpenAICompatibleLLM("http://llm/v1/", "key", "m", client=client, max_attempts=3)

    with pytest.raises(LLMError, match="rate limit"):
        asyncio.run(llm.chat([], []))
    assert len(seen) == 3
