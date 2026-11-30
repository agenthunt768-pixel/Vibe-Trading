"""Tests for trimming wide Unusual Whales MCP results (Unusual Whales fork)."""

from __future__ import annotations

import json
from typing import Any

from src.tools import uw_result_trim as trim


def _wide_row(ticker: str) -> dict[str, Any]:
    row = {f"extra_field_{i}": i for i in range(80)}
    row.update(
        ticker=ticker,
        close="10.5",
        call_volume=100,
        put_volume=50,
        net_premium="1234.5",
        dir_delta="99",
        avg_7_day_volume=70,
        gex_ratio="0.3",
    )
    return row


def test_extend_parameters_only_for_uw() -> None:
    schema = {"type": "object", "properties": {"limit": {"type": "integer"}}}
    extended = trim.extend_parameters("unusualwhales", schema)
    assert "fields" in extended["properties"]
    assert "fields" not in schema["properties"]  # original untouched
    assert trim.extend_parameters("robinhood", schema) is schema


def test_split_fields_removes_local_argument() -> None:
    args, fields = trim.split_fields("unusualwhales", {"limit": 5, "fields": "gex_ratio, iv30d"})
    assert args == {"limit": 5}
    assert fields == ["gex_ratio", "iv30d"]
    args, fields = trim.split_fields("other", {"fields": ["x"]})
    assert args == {"fields": ["x"]} and fields == []


def test_wide_structured_rows_keep_core_referenced_and_requested_fields() -> None:
    payload = {"status": "ok", "data": {"data": [_wide_row("PINS"), _wide_row("TMC")]}}
    args = {"min_dir_delta": 0, "order": "net_premium", "query": "avg_7_day_volume > 5000"}
    out = trim.trim_payload("unusualwhales", args, ["gex_ratio"], payload)

    rows = out["data"]["data"]
    assert set(rows[0]) == {
        "ticker", "close", "call_volume", "put_volume", "net_premium",
        "dir_delta", "avg_7_day_volume", "gex_ratio",
    }
    assert out["uw_trim"]["dropped_field_count"] == 80
    assert "extra_field_0" in out["uw_trim"]["available_fields"]
    assert len(json.dumps(out)) < 10_000


def test_text_only_json_result_is_trimmed() -> None:
    text = json.dumps({"data": [_wide_row(f"T{i}") for i in range(10)]})
    payload = {"status": "ok", "text": text, "content": [{"type": "text", "text": text}]}
    out = trim.trim_payload("unusualwhales", {}, [], payload)
    rows = json.loads(out["text"])["data"]
    assert "extra_field_5" not in rows[0] and rows[0]["ticker"] == "T0"
    assert out["content"] == []
    assert len(json.dumps(out)) < 10_000


def test_narrow_results_errors_and_other_servers_pass_through() -> None:
    narrow = {"status": "ok", "data": {"data": [{"ticker": "AAPL", "close": 1}]}}
    assert trim.trim_payload("unusualwhales", {}, [], json.loads(json.dumps(narrow))) == narrow
    wide = {"status": "ok", "data": [_wide_row("X")]}
    assert trim.trim_payload("other", {}, [], json.loads(json.dumps(wide))) == wide
    error = {"status": "error", "error": "boom"}
    assert trim.trim_payload("unusualwhales", {}, [], dict(error)) == error


def test_top_level_wide_list() -> None:
    out = trim.trim_payload("unusualwhales", {}, [], {"status": "ok", "data": [_wide_row("X")]})
    assert out["data"] == [{"ticker": "X", "close": "10.5", "call_volume": 100, "put_volume": 50, "net_premium": "1234.5"}]
