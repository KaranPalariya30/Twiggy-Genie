"""Run the sample intents through the real agent, MCP server and Commerce API.

    python -m evals.run_evals --rpm 10          (resumes where it stopped)
    python -m evals.run_evals --fresh --limit 3

A simulated user sends the intent, asks to see a preview, then says yes. It also
answers yes to the approval prompts, which are counted.
"""

import argparse
import asyncio
import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
from mcp_types import ElicitResult

from evals.evaluator import evaluate
from evals.metrics import summarize
from genie_agent.config import get_settings
from genie_agent.llm import LLMError, OpenAICompatibleLLM
from genie_agent.mcp_session import connect
from genie_agent.orchestrator import GenieAgent

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "evals" / "reports" / "results.json"
PREVIEW = ("Add the best match for exactly what I asked, within my limits, and show me the "
           "order preview. If nothing matches, do not add anything.")
CONFIRM = "Yes, place the order."


class PacedLLM:
    """Spaces calls to respect a requests-per-minute limit, and counts the waiting."""

    def __init__(self, llm: Any, rpm: float) -> None:
        self.llm, self.gap = llm, 60 / rpm
        self.last, self.waited = 0.0, 0.0

    async def chat(self, messages: list, tools: list) -> Any:
        pause = max(0.0, self.last + self.gap - time.monotonic())
        await asyncio.sleep(pause)
        self.waited += pause
        self.last = time.monotonic()
        return await self.llm.chat(messages, tools)


async def run_intent(intent: dict, llm: PacedLLM, settings: Any) -> dict:
    async with httpx.AsyncClient(base_url=settings.commerce_api_url, timeout=30) as api:
        response = await api.post("/api/eval/token", json=intent["profile"])
        response.raise_for_status()
        token = response.json()["token"]
        api.headers["Authorization"] = f"Bearer {token}"
        approvals: list[str] = []

        async def approve(context: Any, params: Any) -> ElicitResult:
            approvals.append(params.message)
            return ElicitResult(action="accept", content={"approve": True})

        run: dict[str, Any] = {"turns": [], "previewed": False}
        totals = {"tool_calls": 0, "llm_calls": 0, "prompt_tokens": 0, "completion_tokens": 0}
        started, waited = time.monotonic(), llm.waited

        async with connect(settings.mcp_url, token, approve) as tools:
            agent = GenieAgent(llm, tools)

            async def say(text: str) -> None:
                result = await agent.run_turn(text)
                calls = [{"name": s.name, "arguments": s.arguments, "ok": s.succeeded,
                          "blocked": s.blocked} for s in result.trace]
                run["turns"].append({"user": text, "reply": result.reply, "tools": calls})
                run["previewed"] |= any(c["name"] == "preview_order" and c["ok"] for c in calls)
                totals["tool_calls"] += len(calls)
                totals["llm_calls"] += result.llm_calls
                totals["prompt_tokens"] += result.prompt_tokens
                totals["completion_tokens"] += result.completion_tokens

            await say(intent["text"])
            if not intent["expect"].get("asks_clarifying_question"):
                if not run["previewed"]:
                    await say(PREVIEW)
                if run["previewed"]:
                    await say(CONFIRM)

        orders = (await api.get("/api/orders")).json()
        cart = (await api.get("/api/cart")).json()
        run["order"] = orders[0] if orders else None
        run["cart"] = cart if cart["items"] else None
        run["approvals"] = len(approvals)

    latency = time.monotonic() - started - (llm.waited - waited)
    return {**run, **totals, "latency_seconds": round(latency, 2)}


def save(data: dict) -> None:
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    RESULTS.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


async def main(args: argparse.Namespace) -> None:
    settings = get_settings()
    raw = ROOT / "data" / "raw"
    intents = json.loads((raw / "intents.json").read_text(encoding="utf-8-sig"))
    dishes = {d["id"]: d for d in json.loads((raw / "dishes.json").read_text(encoding="utf-8-sig"))}
    restaurants = {r["id"]: r for r in json.loads(
        (raw / "restaurants.json").read_text(encoding="utf-8-sig"))}
    if args.rescore:  # re-judge saved conversations; no model calls, nothing overwritten
        saved = json.loads(args.rescore.read_text(encoding="utf-8"))["results"]
        scores = []
        for intent in intents:
            run = saved.get(str(intent["id"]))
            if run:
                score = evaluate(intent, run, dishes, restaurants)
                scores.append({**run, **score})
                if not score["passed"]:
                    print(f"{intent['id']:>3} FAIL {'; '.join(score['failures'])}")
        print(json.dumps(summarize(scores, 0, 0), indent=2))
        return
    llm = PacedLLM(OpenAICompatibleLLM(
        settings.llm_base_url, settings.llm_api_key.get_secret_value(), settings.llm_model
    ), args.rpm)

    data: dict = {"model": settings.llm_model, "results": {}}
    if RESULTS.exists() and not args.fresh:
        data = json.loads(RESULTS.read_text(encoding="utf-8"))
        if data["model"] != settings.llm_model:
            raise SystemExit("Saved results use another model. Run with --fresh.")

    todo = [i for i in intents if str(i["id"]) not in data["results"]][: args.limit]
    for intent in todo:
        print(f"intent {intent['id']} running...", flush=True)
        try:
            run = await run_intent(intent, llm, settings)
        except LLMError as error:
            print(f"Stopped at intent {intent['id']}: {error}\nRun again later to resume.")
            break
        except Exception as error:  # report and continue; it is retried on the next run
            print(f"Intent {intent['id']} crashed: {type(error).__name__}: {error}")
            continue
        score = evaluate(intent, run, dishes, restaurants)
        data["results"][str(intent["id"])] = {"text": intent["text"], **run, **score}
        data["updated_at"] = datetime.now(UTC).isoformat()
        data["summary"] = summarize(list(data["results"].values()),
                                    args.input_price, args.output_price)
        save(data)
        print(f"{intent['id']:>3} {'PASS' if score['passed'] else 'FAIL'} "
              f"{'; '.join(score['failures'])}")
    print(json.dumps(data.get("summary", {}), indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evaluate Genie on the sample intents")
    parser.add_argument("--rpm", type=float, default=10, help="model requests per minute")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--rescore", type=Path, help="re-judge a saved results file")
    parser.add_argument("--fresh", action="store_true", help="discard saved results")
    parser.add_argument("--input-price", type=float, default=0, help="USD per million tokens")
    parser.add_argument("--output-price", type=float, default=0)
    asyncio.run(main(parser.parse_args()))
