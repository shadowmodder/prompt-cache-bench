"""ASCII table and JSON report formatting."""
from __future__ import annotations
import json


def ascii_table(result_dict: dict) -> str:
    """Format a BenchResult.to_dict() as an ASCII report."""
    d = result_dict
    lat = d["latency_ms"]
    cost = d["cost"]

    lines = [
        f"Model:          {d['model']}",
        f"Context tokens: {d['context_tokens']:,}",
        f"Total calls:    {d['total_calls']}",
        f"Cache hit rate: {cost['hit_rate'] * 100:.1f}%",
        "",
        "── Latency ──────────────────────────",
        f"  Cache miss avg:  {lat['cache_miss_avg']:.0f} ms",
        f"  Cache hit avg:   {lat['cache_hit_avg']:.0f} ms",
    ]
    if lat["speedup_x"]:
        lines.append(f"  Speedup:         {lat['speedup_x']:.1f}×")

    lines += [
        "",
        "── Cost ─────────────────────────────",
        f"  Without cache:   ${cost['total_nocache_usd']:.4f}",
        f"  With cache:      ${cost['total_actual_usd']:.4f}",
        f"  Saved:           ${cost['total_saved_usd']:.4f}  ({cost['savings_pct']}%)",
    ]
    return "\n".join(lines)


def to_json(result_dict: dict, indent: int = 2) -> str:
    return json.dumps(result_dict, indent=indent)
