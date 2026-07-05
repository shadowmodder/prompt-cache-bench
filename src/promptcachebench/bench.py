"""Benchmark harness: measures cache hit rate, latency delta, and cost savings."""
from __future__ import annotations
import time
from dataclasses import dataclass, field
from typing import Callable

from .cost import CallCost, summarise_costs


@dataclass
class CallResult:
    query: str
    latency_ms: float
    input_tokens: int
    output_tokens: int
    cache_write_tokens: int
    cache_read_tokens: int
    cache_hit: bool
    text: str = ""


@dataclass
class BenchResult:
    model: str
    context_tokens: int
    calls: list[CallResult] = field(default_factory=list)

    def hit_calls(self) -> list[CallResult]:
        return [c for c in self.calls if c.cache_hit]

    def miss_calls(self) -> list[CallResult]:
        return [c for c in self.calls if not c.cache_hit]

    def avg_latency_ms(self, subset=None) -> float:
        subset = subset or self.calls
        return sum(c.latency_ms for c in subset) / len(subset) if subset else 0.0

    def cost_summary(self) -> dict:
        costs = [
            CallCost(
                input_tokens=c.input_tokens,
                output_tokens=c.output_tokens,
                cache_write_tokens=c.cache_write_tokens,
                cache_read_tokens=c.cache_read_tokens,
                model=self.model,
            )
            for c in self.calls
        ]
        return summarise_costs(costs)

    def to_dict(self) -> dict:
        hits = self.hit_calls()
        misses = self.miss_calls()
        cost = self.cost_summary()
        return {
            "model": self.model,
            "context_tokens": self.context_tokens,
            "total_calls": len(self.calls),
            "cache_hit_rate": cost["hit_rate"],
            "latency_ms": {
                "cache_miss_avg": round(self.avg_latency_ms(misses), 1),
                "cache_hit_avg": round(self.avg_latency_ms(hits), 1),
                "speedup_x": round(
                    self.avg_latency_ms(misses) / self.avg_latency_ms(hits), 2
                ) if hits and misses else None,
            },
            "cost": cost,
        }


def run_bench(
    client,
    model: str,
    context: str,
    queries: list[str],
    max_tokens: int = 256,
) -> BenchResult:
    """Run a caching benchmark.

    Sends each query against a large cached context. The first call writes
    the cache; subsequent calls should read from it.

    Args:
        client:     ``anthropic.Anthropic()`` instance.
        model:      Model to benchmark.
        context:    The large document to cache. Should be ≥ 1024 tokens.
        queries:    Questions to ask against the cached context.
        max_tokens: Max output tokens per call.

    Returns:
        BenchResult with per-call latency and token counts.
    """
    result = BenchResult(model=model, context_tokens=0)

    for query in queries:
        messages = [
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": context,
                        "cache_control": {"type": "ephemeral"},
                    },
                    {
                        "type": "text",
                        "text": query,
                    },
                ],
            }
        ]

        t0 = time.perf_counter()
        response = client.messages.create(
            model=model,
            max_tokens=max_tokens,
            messages=messages,
        )
        latency_ms = (time.perf_counter() - t0) * 1000

        usage = response.usage
        cw = getattr(usage, "cache_creation_input_tokens", 0) or 0
        cr = getattr(usage, "cache_read_input_tokens", 0) or 0

        cr_result = CallResult(
            query=query,
            latency_ms=latency_ms,
            input_tokens=getattr(usage, "input_tokens", 0),
            output_tokens=getattr(usage, "output_tokens", 0),
            cache_write_tokens=cw,
            cache_read_tokens=cr,
            cache_hit=cr > 0,
            text=next(
                (b.text for b in response.content if getattr(b, "type", None) == "text"),
                "",
            ),
        )
        result.calls.append(cr_result)

        if result.context_tokens == 0:
            result.context_tokens = cw or cr or cr_result.input_tokens

    return result
