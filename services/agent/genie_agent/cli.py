"""Chat with Genie in the terminal: python -m genie_agent.cli"""

import argparse
import asyncio
from typing import Any

import httpx
import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from mcp_types import ElicitResult

from genie_agent.config import Settings, get_settings
from genie_agent.llm import LLMError, OpenAICompatibleLLM
from genie_agent.orchestrator import GenieAgent


async def ask_human(context: Any, params: Any) -> ElicitResult:
    """The approval prompt. Only what the person types here counts."""
    print(f"\n--- APPROVAL NEEDED ---\n{params.message}")
    answer = await asyncio.to_thread(input, "Type yes to approve, anything else to refuse: ")
    return ElicitResult(action="accept", content={"approve": answer.strip().lower() == "yes"})


def test_token(settings: Settings, args: argparse.Namespace) -> str:
    """A fresh eval user (development only)."""
    body = {"diet": args.diet, "allergens": args.allergens, "city": args.city}
    if args.budget:
        body["budget"] = args.budget
    response = httpx.post(f"{settings.commerce_api_url}/api/eval/token", json=body, timeout=15)
    response.raise_for_status()
    return response.json()["token"]


async def chat(args: argparse.Namespace) -> None:
    settings = get_settings()
    llm = OpenAICompatibleLLM(
        settings.llm_base_url, settings.llm_api_key.get_secret_value(), settings.llm_model
    )
    headers = {"Authorization": f"Bearer {test_token(settings, args)}"}
    timeout = httpx2.Timeout(15, read=300)  # a person may take a while to approve
    async with httpx2.AsyncClient(headers=headers, timeout=timeout) as http:
        transport = streamable_http_client(settings.mcp_url, http_client=http)
        async with Client(transport, elicitation_callback=ask_human) as tools:
            agent = GenieAgent(llm, tools)
            allergies = ", ".join(args.allergens) or "none"
            print(f"Genie is ready ({args.diet}, allergies: {allergies}, {args.city}).")
            print("Type exit to quit.")
            while True:
                text = (await asyncio.to_thread(input, "\nYou: ")).strip()
                if text.lower() in {"exit", "quit"}:
                    return
                if not text:
                    continue
                try:
                    result = await agent.run_turn(text)
                except LLMError as error:
                    print(f"Genie: {error}")
                    continue
                for step in result.trace:
                    mark = "ok" if step.succeeded else "failed"
                    if step.blocked:
                        mark = "waiting for your reply"
                    print(f"  [tool] {step.name} {step.arguments} -> {mark}")
                print(f"Genie: {result.reply}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Chat with Genie")
    parser.add_argument("--diet", default="veg", choices=["veg", "jain", "eggetarian", "nonveg"])
    parser.add_argument("--allergens", nargs="*", default=[])
    parser.add_argument("--city", default="Bengaluru")
    parser.add_argument("--budget", type=float)
    asyncio.run(chat(parser.parse_args()))


if __name__ == "__main__":
    main()
