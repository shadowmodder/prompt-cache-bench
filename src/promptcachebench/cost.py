"""Anthropic prompt-cache cost model.

Prices per million tokens (MTok) as of mid-2025.
Cache write costs 125% of base input price.
Cache read costs 10% of base input price.
"""
from __future__ import annotations
from dataclasses import dataclass

# (input_per_mtok, output_per_mtok, cache_write_per_mtok, cache_read_per_mtok)
_PRICES: dict[str, tuple[float, float, float, float]] = {
    "claude-opus-4-8":    (15.00, 75.00, 18.75, 1.50),
    "claude-sonnet-4-6":  ( 3.00, 15.00,  3.75, 0.30),
    "claude-haiku-4-5":   ( 0.80,  4.00,  1.00, 0.08),
}
_PRICES["claude-opus-4-8-20251101"] = _PRICES["claude-opus-4-8"]
_PRICES["claude-sonnet-4-6-20251101"] = _PRICES["claude-sonnet-4-6"]


@dataclass
class CallCost:
    input_tokens: int
    output_tokens: int
    cache_write_tokens: int
    cache_read_tokens: int
    model: str

    @property
    def _prices(self) -> tuple[float, float, float, float]:
        for key, prices in _PRICES.items():
            if self.model.startswith(key) or key.startswith(self.model):
                return prices
        # Fallback to Sonnet pricing
        return _PRICES["claude-sonnet-4-6"]

    @property
    def actual_usd(self) -> float:
        pi, po, pw, pr = self._prices
        return (
            self.input_tokens     * pi / 1_000_000
            + self.output_tokens  * po / 1_000_000
            + self.cache_write_tokens * pw / 1_000_000
            + self.cache_read_tokens  * pr / 1_000_000
        )

    @property
    def nocache_usd(self) -> float:
        """What this call would have cost with no caching at all."""
        pi, po, _, _ = self._prices
        total_input = self.input_tokens + self.cache_write_tokens + self.cache_read_tokens
        return total_input * pi / 1_000_000 + self.output_tokens * po / 1_000_000

    @property
    def saved_usd(self) -> float:
        return self.nocache_usd - self.actual_usd

    @property
    def cache_hit(self) -> bool:
        return self.cache_read_tokens > 0


def summarise_costs(calls: list[CallCost]) -> dict:
    total_actual = sum(c.actual_usd for c in calls)
    total_nocache = sum(c.nocache_usd for c in calls)
    hits = sum(1 for c in calls if c.cache_hit)
    return {
        "calls": len(calls),
        "cache_hits": hits,
        "hit_rate": hits / len(calls) if calls else 0.0,
        "total_actual_usd": round(total_actual, 6),
        "total_nocache_usd": round(total_nocache, 6),
        "total_saved_usd": round(total_nocache - total_actual, 6),
        "savings_pct": round((1 - total_actual / total_nocache) * 100, 1) if total_nocache else 0.0,
    }
