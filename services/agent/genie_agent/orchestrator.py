"""The agent loop: ask the model, run the tools it picks, repeat until it answers."""

import json
from dataclasses import dataclass, field
from collections.abc import Awaitable, Callable
from typing import Any, Protocol

from genie_agent.conversation import Conversation
from genie_agent.llm import LLM
from genie_agent.policies import TurnPolicy


class ToolClient(Protocol):
    """What the agent needs from an MCP client (mcp.Client fits)."""

    async def list_tools(self) -> Any: ...
    async def call_tool(self, name: str, arguments: dict[str, Any]) -> Any: ...


@dataclass
class ToolTrace:
    name: str
    arguments: dict[str, Any]
    succeeded: bool
    blocked: bool = False  # stopped by our own policy, not an error


@dataclass
class TurnResult:
    reply: str
    trace: list[ToolTrace] = field(default_factory=list)
    llm_calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0


EventHandler = Callable[[str, dict[str, Any]], Awaitable[None]]


def simplify_schema(schema: Any) -> Any:
    """Drop JSON Schema extras that some providers reject, e.g. `X or null`."""
    if isinstance(schema, list):
        return [simplify_schema(item) for item in schema]
    if not isinstance(schema, dict):
        return schema
    options = schema.get("anyOf")
    if options:
        real = [option for option in options if option.get("type") != "null"]
        if len(real) == 1:
            rest = {k: v for k, v in schema.items() if k != "anyOf"}
            return simplify_schema(rest | real[0])
    result = {}
    for key, value in schema.items():
        if key == "properties":  # keys here are argument names, keep all of them
            result[key] = {name: simplify_schema(item) for name, item in value.items()}
        elif key not in ("title", "default"):
            result[key] = simplify_schema(value)
    return result


class GenieAgent:
    def __init__(
        self,
        llm: LLM,
        tools: ToolClient,
        max_steps: int = 8,
        conversation: Conversation | None = None,
        on_event: EventHandler | None = None,
    ) -> None:
        self.llm = llm
        self.tools = tools
        self.max_steps = max_steps
        self.conversation = conversation or Conversation()
        self.on_event = on_event

    async def _emit(self, kind: str, data: dict[str, Any]) -> None:
        if self.on_event:
            await self.on_event(kind, data)

    async def _tool_specs(self) -> list[dict[str, Any]]:
        listed = await self.tools.list_tools()
        return [
            {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description or "",
                    "parameters": simplify_schema(tool.input_schema),
                },
            }
            for tool in listed.tools
        ]

    async def _call(self, name: str, arguments: dict[str, Any]) -> tuple[str, bool]:
        try:
            result = await self.tools.call_tool(name, arguments)
        except Exception as error:  # a broken tool call must not end the chat
            return f"Tool failed: {error}", False
        if result.is_error:
            return " ".join(getattr(part, "text", "") for part in result.content), False
        return json.dumps(result.structured_content, ensure_ascii=False), True

    async def run_turn(self, text: str) -> TurnResult:
        specs = await self._tool_specs()
        names = {spec["function"]["name"] for spec in specs}
        policy = TurnPolicy()
        outcome = TurnResult(reply="")
        self.conversation.start_turn(text)
        try:
            for _ in range(self.max_steps):
                answer = await self.llm.chat(self.conversation.messages(), specs)
                outcome.llm_calls += 1
                outcome.prompt_tokens += answer.usage.get("prompt_tokens", 0)
                outcome.completion_tokens += answer.usage.get("completion_tokens", 0)
                self.conversation.add(answer.message)

                calls = answer.message.get("tool_calls")
                if not calls:
                    outcome.reply = answer.message.get("content") or "Sorry, please rephrase."
                    return outcome
                for call in calls:
                    await self._run_call(call, names, policy, outcome)
        except BaseException:  # includes cancellation
            self.conversation.discard_turn()  # never keep a half-finished exchange
            raise
        outcome.reply = "I could not finish that in a few steps. Please try a simpler request."
        self.conversation.add({"role": "assistant", "content": outcome.reply})
        return outcome

    async def _run_call(
        self, call: dict[str, Any], names: set[str], policy: TurnPolicy, outcome: TurnResult
    ) -> None:
        name = call["function"]["name"]
        arguments: dict[str, Any] = {}
        succeeded = False
        blocked = False
        try:
            arguments = json.loads(call["function"].get("arguments") or "{}")
            if not isinstance(arguments, dict):
                raise ValueError
        except ValueError:
            content = "Invalid arguments: send a JSON object."
        else:
            refusal = policy.blocked(name)
            if name not in names:
                content = f"Unknown tool: {name}"
            elif refusal:
                content, blocked = refusal, True
            else:
                await self._emit("tool_start", {"name": name, "arguments": arguments})
                content, succeeded = await self._call(name, arguments)
        policy.record(name, succeeded)
        event: dict[str, Any] = {"name": name, "ok": succeeded, "blocked": blocked}
        if succeeded:
            event["result"] = json.loads(content)  # lets the web app draw cards
        await self._emit("tool_end", event)
        outcome.trace.append(ToolTrace(name, arguments, succeeded, blocked))
        self.conversation.add({"role": "tool", "tool_call_id": call["id"], "content": content})
