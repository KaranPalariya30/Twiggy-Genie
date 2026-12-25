"""Web service for the Genie chat. Run: python -m genie_agent.server

POST /api/chat answers with a stream of events (Server-Sent Events):
  tool_start, tool_end, approval_required, reply, error, done
"""

import asyncio
import json
import logging
import uuid
from collections import OrderedDict
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass, field
from functools import partial
from typing import Any

import httpx
import uvicorn
from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from mcp_types import ElicitResult
from pydantic import BaseModel, ConfigDict, Field

from genie_agent.config import Settings, get_settings
from genie_agent.conversation import Conversation
from genie_agent.llm import LLM, LLMError, OpenAICompatibleLLM
from genie_agent.mcp_session import connect
from genie_agent.orchestrator import GenieAgent

logger = logging.getLogger(__name__)
MAX_SESSIONS = 200
HEARTBEAT_SECONDS = 10


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(min_length=1, max_length=1000)


class ApprovalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    approve: bool


@dataclass
class Session:
    """One user's chat. Kept in memory: it is lost on restart."""

    conversation: Conversation = field(default_factory=Conversation)
    busy: bool = False
    approvals: dict[str, asyncio.Future] = field(default_factory=dict)


def create_app(
    llm: LLM,
    settings: Settings,
    connector: Callable[..., Any] | None = None,
    identity: httpx.AsyncClient | None = None,
    approval_timeout: float = 240,
) -> FastAPI:
    connector = connector or partial(connect, settings.mcp_url)
    identity = identity or httpx.AsyncClient(base_url=settings.commerce_api_url, timeout=15)
    sessions: OrderedDict[str, Session] = OrderedDict()
    running: set[asyncio.Task] = set()

    app = FastAPI(title="Genie Agent", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )

    async def authenticate(authorization: str | None) -> tuple[str, str]:
        """Return (user key, token). The Commerce API decides whether the token is valid."""
        scheme, _, token = (authorization or "").partition(" ")
        if scheme.lower() != "bearer" or not token:
            raise HTTPException(401, "Not authenticated")
        try:
            response = await identity.get("/api/me", headers={"Authorization": f"Bearer {token}"})
        except httpx.HTTPError:
            raise HTTPException(503, "Commerce API is unreachable") from None
        if response.status_code != 200:
            raise HTTPException(401, "Not authenticated")
        return response.json()["email"], token

    def session_for(user: str) -> Session:
        session = sessions.pop(user, None) or Session()
        sessions[user] = session  # most recently used goes last
        for key in list(sessions):
            if len(sessions) <= MAX_SESSIONS:
                break
            if not sessions[key].busy:
                del sessions[key]
        return session

    async def run_turn(session: Session, token: str, text: str, events: asyncio.Queue) -> None:
        async def ask_user(context: Any, params: Any) -> ElicitResult:
            """Wait for the person to press a button. No answer means no order."""
            approval_id = uuid.uuid4().hex
            answer = asyncio.get_running_loop().create_future()
            session.approvals[approval_id] = answer
            await events.put(
                ("approval_required", {"approval_id": approval_id, "message": params.message})
            )
            try:
                approve = await asyncio.wait_for(answer, approval_timeout)
            except TimeoutError:
                return ElicitResult(action="cancel")
            finally:
                session.approvals.pop(approval_id, None)
            return ElicitResult(action="accept", content={"approve": approve})

        async def on_event(kind: str, data: dict[str, Any]) -> None:
            await events.put((kind, data))

        try:
            async with connector(token, ask_user) as tools:
                agent = GenieAgent(llm, tools, conversation=session.conversation, on_event=on_event)
                result = await agent.run_turn(text)
            await events.put(("reply", {"text": result.reply}))
        except LLMError as error:
            await events.put(("error", {"message": str(error)}))
        except Exception:
            logger.exception("Chat turn failed")
            await events.put(("error", {"message": "Something went wrong. Please try again."}))
        finally:
            session.busy = False
            events.put_nowait(("done", {}))

    async def stream(task: asyncio.Task, events: asyncio.Queue) -> AsyncIterator[str]:
        try:
            while True:
                try:
                    kind, data = await asyncio.wait_for(events.get(), HEARTBEAT_SECONDS)
                except TimeoutError:
                    yield ": waiting\n\n"  # keeps the connection open, detects a closed one
                    continue
                yield f"event: {kind}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
                if kind == "done":
                    return
        finally:
            if not task.done():  # the browser went away: stop, and approve nothing
                task.cancel()

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "service": "genie-agent"}

    @app.post("/api/chat")
    async def chat(
        data: ChatRequest, authorization: str | None = Header(default=None)
    ) -> StreamingResponse:
        user, token = await authenticate(authorization)
        session = session_for(user)
        if session.busy:
            raise HTTPException(409, "Please wait for the current reply")
        session.busy = True
        events: asyncio.Queue = asyncio.Queue()
        task = asyncio.create_task(run_turn(session, token, data.message, events))
        running.add(task)
        task.add_done_callback(running.discard)
        return StreamingResponse(
            stream(task, events),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    @app.post("/api/approvals/{approval_id}", status_code=204)
    async def approve(
        approval_id: str,
        data: ApprovalRequest,
        authorization: str | None = Header(default=None),
    ) -> None:
        user, _ = await authenticate(authorization)
        session = sessions.get(user)
        answer = session.approvals.get(approval_id) if session else None
        if answer is None or answer.done():
            raise HTTPException(404, "No such approval is waiting")
        answer.set_result(data.approve)

    @app.delete("/api/chat", status_code=204)
    async def reset(authorization: str | None = Header(default=None)) -> None:
        user, _ = await authenticate(authorization)
        if user in sessions and not sessions[user].busy:
            del sessions[user]

    return app


def main() -> None:
    settings = get_settings()
    llm = OpenAICompatibleLLM(
        settings.llm_base_url, settings.llm_api_key.get_secret_value(), settings.llm_model
    )
    uvicorn.run(create_app(llm, settings), host="127.0.0.1", port=settings.agent_port)


if __name__ == "__main__":
    main()
