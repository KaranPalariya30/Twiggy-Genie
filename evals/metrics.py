from statistics import mean
from typing import Any


def summarize(results: list[dict[str, Any]], input_price: float, output_price: float) -> dict:
    """Prices are in US dollars per million tokens (0 on a free tier)."""
    if not results:
        return {"intents": 0}
    tokens_in = sum(r["prompt_tokens"] for r in results)
    tokens_out = sum(r["completion_tokens"] for r in results)
    counts = {
        f"{kind}_violations": sum(len(r["violations"][kind]) for r in results)
        for kind in ("allergen", "diet", "budget")
    }
    return {
        "intents": len(results),
        "passed": sum(r["passed"] for r in results),
        "success_rate": round(sum(r["passed"] for r in results) / len(results), 3),
        **counts,
        "avg_tool_calls": round(mean(r["tool_calls"] for r in results), 2),
        "avg_llm_calls": round(mean(r["llm_calls"] for r in results), 2),
        "avg_latency_seconds": round(mean(r["latency_seconds"] for r in results), 2),
        "prompt_tokens": tokens_in,
        "completion_tokens": tokens_out,
        "estimated_cost_usd": round((tokens_in * input_price + tokens_out * output_price) / 1e6, 4),
    }
