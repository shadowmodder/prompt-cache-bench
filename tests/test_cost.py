"""Tests for cost model and report formatting — no API key required."""
import pytest
from promptcachebench.cost import CallCost, summarise_costs
from promptcachebench.report import ascii_table, to_json


def _call(model="claude-sonnet-4-6", input=1000, output=200, cw=0, cr=0):
    return CallCost(input_tokens=input, output_tokens=output,
                    cache_write_tokens=cw, cache_read_tokens=cr, model=model)


def test_no_cache_cost():
    c = _call(input=1_000_000, output=0)
    assert abs(c.actual_usd - 3.0) < 0.01   # $3/MTok sonnet
    assert c.nocache_usd == c.actual_usd
    assert c.saved_usd == 0.0
    assert not c.cache_hit


def test_cache_write_costs_more_than_input():
    c = _call(input=0, output=0, cw=1_000_000)
    assert c.actual_usd > 3.0   # 125% of $3 = $3.75


def test_cache_read_costs_less_than_input():
    c = _call(input=0, output=0, cr=1_000_000)
    assert c.actual_usd < 3.0   # 10% of $3 = $0.30


def test_cache_hit_flag():
    assert not _call(cr=0).cache_hit
    assert _call(cr=100).cache_hit


def test_savings_on_repeated_reads():
    # 1M tokens read from cache instead of input
    c = _call(input=0, output=0, cr=1_000_000)
    assert c.saved_usd > 0
    assert c.saved_usd == pytest.approx(c.nocache_usd - c.actual_usd, rel=1e-6)


def test_opus_more_expensive_than_sonnet():
    opus = _call("claude-opus-4-8", input=1_000_000)
    sonnet = _call("claude-sonnet-4-6", input=1_000_000)
    assert opus.actual_usd > sonnet.actual_usd


def test_summarise_costs_hit_rate():
    calls = [_call(cr=0), _call(cr=500), _call(cr=500)]
    summary = summarise_costs(calls)
    assert summary["cache_hits"] == 2
    assert abs(summary["hit_rate"] - 2/3) < 1e-6


def test_summarise_costs_savings():
    calls = [_call(cr=1_000_000)] * 5
    summary = summarise_costs(calls)
    assert summary["total_saved_usd"] > 0
    assert summary["savings_pct"] > 0


def test_summarise_costs_empty():
    assert summarise_costs([]) == {
        "calls": 0, "cache_hits": 0, "hit_rate": 0.0,
        "total_actual_usd": 0.0, "total_nocache_usd": 0.0,
        "total_saved_usd": 0.0, "savings_pct": 0.0,
    }


def test_ascii_table_output():
    from promptcachebench.bench import BenchResult, CallResult
    br = BenchResult(model="claude-sonnet-4-6", context_tokens=5000)
    br.calls = [
        CallResult("q1", 800, 100, 50, 5000, 0, False),
        CallResult("q2", 200, 20,  50, 0, 5000, True),
        CallResult("q3", 210, 20,  50, 0, 5000, True),
    ]
    table = ascii_table(br.to_dict())
    assert "Cache hit rate" in table
    assert "Speedup" in table
    assert "Saved" in table


def test_to_json_is_valid():
    import json
    from promptcachebench.bench import BenchResult, CallResult
    br = BenchResult(model="claude-sonnet-4-6", context_tokens=1000)
    br.calls = [CallResult("q", 100, 10, 10, 0, 1000, True)]
    data = json.loads(to_json(br.to_dict()))
    assert data["model"] == "claude-sonnet-4-6"
