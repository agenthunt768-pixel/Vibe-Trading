"""Tests for unusualwhales_loader (Unusual Whales fork).

All HTTP is mocked: ``throttled_get_json`` is patched on the loader module, so
no test reaches the live UW API.
"""

from __future__ import annotations

from typing import Any, Dict, List

import pandas as pd
import pytest

from backtest.loaders import unusualwhales_loader as uw
from backtest.loaders.registry import FALLBACK_CHAINS, VALID_SOURCES, price_caliber
from tests.loader_contract import assert_loader_contract


def _daily_row(date: str, close: float, session: str = "r") -> Dict[str, Any]:
    return {
        "date": date,
        "open": str(close - 1),
        "high": str(close + 1),
        "low": str(close - 2),
        "close": str(close),
        "volume": 1000 if session == "r" else 10,
        "total_volume": 1100,
        "market_time": session,
    }


def _daily_page(dates: List[str]) -> Dict[str, Any]:
    """UW returns newest first with pre/regular/post rows per day."""
    rows: List[Dict[str, Any]] = []
    for i, date in enumerate(sorted(dates, reverse=True)):
        close = 100.0 + i
        rows.append(_daily_row(date, close + 0.5, "po"))
        rows.append(_daily_row(date, close, "r"))
        rows.append(_daily_row(date, close - 0.5, "pr"))
    return {"data": rows}


@pytest.fixture(autouse=True)
def _key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(uw, "_api_key", lambda: "test-key")
    monkeypatch.setattr(uw, "cached_loader_fetch", lambda **kw: kw["fetch"]())


def test_registration() -> None:
    assert "unusualwhales" in VALID_SOURCES
    assert "unusualwhales" in FALLBACK_CHAINS["us_equity"]
    assert price_caliber("unusualwhales", "us_equity") == "split"


def test_symbol_and_interval_mapping() -> None:
    assert uw._to_uw_symbol("aapl.us") == "AAPL"
    assert uw._to_uw_symbol("SPY") == "SPY"
    assert uw._is_supported("AAPL.US")
    assert not uw._is_supported("0700.HK")
    assert not uw._is_supported("^SPX")
    assert uw._candle_size("1D") == "1d"
    assert uw._candle_size("5m") == "5m"
    assert uw._candle_size("1H") == "1h"
    assert uw._candle_size("1M") is None  # month, not minute
    assert uw._candle_size("1W") is None


def test_daily_keeps_regular_session_and_sends_bearer(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: List[Dict[str, Any]] = []

    def fake_get(url: str, **kwargs: Any) -> Dict[str, Any]:
        calls.append({"url": url, **kwargs})
        return _daily_page(["2025-03-03", "2025-03-04", "2025-03-05"])

    monkeypatch.setattr(uw, "throttled_get_json", fake_get)
    out = uw.DataLoader().fetch(["AAPL.US"], "2025-03-03", "2025-03-05")

    frame = out["AAPL.US"]
    assert_loader_contract(frame, context="unusualwhales")
    assert list(frame.index.strftime("%Y-%m-%d")) == ["2025-03-03", "2025-03-04", "2025-03-05"]
    assert (frame["volume"] == 1000).all()  # regular-session volume only
    assert calls[0]["url"].endswith("/api/stock/AAPL/ohlc/1d")
    assert calls[0]["headers"]["Authorization"] == "Bearer test-key"
    assert calls[0]["params"] == {"end_date": "2025-03-05"}


def test_daily_pages_back_until_start(monkeypatch: pytest.MonkeyPatch) -> None:
    pages = {
        "2025-12-31": _daily_page(["2025-06-02", "2025-12-31"]),
        "2025-06-01": _daily_page(["2025-01-02", "2025-05-30"]),
    }
    seen: List[str] = []

    def fake_get(url: str, **kwargs: Any) -> Dict[str, Any]:
        end = kwargs["params"]["end_date"]
        seen.append(end)
        return pages.get(end, {"data": []})

    monkeypatch.setattr(uw, "throttled_get_json", fake_get)
    frame = uw.DataLoader().fetch(["MSFT.US"], "2025-01-02", "2025-12-31")["MSFT.US"]

    assert seen == ["2025-12-31", "2025-06-01"]
    assert frame.index.min() == pd.Timestamp("2025-01-02")
    assert frame.index.max() == pd.Timestamp("2025-12-31")


def test_window_older_than_plan_limit_is_left_to_next_source(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_get(url: str, **kwargs: Any) -> Dict[str, Any]:
        if kwargs["params"]["end_date"] == "2025-12-31":
            return _daily_page(["2024-12-31", "2025-12-31"])
        raise RuntimeError("403 earliest date currently available to this token is 2024-12-31")

    monkeypatch.setattr(uw, "throttled_get_json", fake_get)
    assert uw.DataLoader().fetch(["AAPL.US"], "2020-01-02", "2025-12-31") == {}


def test_intraday_one_call_per_weekday(monkeypatch: pytest.MonkeyPatch) -> None:
    dates: List[str] = []

    def fake_get(url: str, **kwargs: Any) -> Dict[str, Any]:
        day = kwargs["params"]["date"]
        dates.append(day)
        return {
            "data": [
                {"start_time": f"{day}T13:25:00Z", "open": "1", "high": "2", "low": "0.5", "close": "1.5", "volume": 5, "market_time": "pr"},
                {"start_time": f"{day}T14:30:00Z", "open": "10", "high": "11", "low": "9", "close": "10.5", "volume": 50, "market_time": "r"},
                {"start_time": f"{day}T14:35:00Z", "open": "10.5", "high": "12", "low": "10", "close": "11", "volume": 60, "market_time": "r"},
            ]
        }

    monkeypatch.setattr(uw, "throttled_get_json", fake_get)
    frame = uw.DataLoader().fetch(["NVDA.US"], "2025-03-07", "2025-03-10", interval="5m")["NVDA.US"]

    assert dates == ["2025-03-07", "2025-03-10"]  # weekend skipped
    assert_loader_contract(frame, context="unusualwhales-5m")
    assert len(frame) == 4
    assert frame.index[0] == pd.Timestamp("2025-03-07 14:30:00")
    assert frame.attrs["timestamp_basis"] == "bar_open"


def test_missing_key_and_unsupported_inputs(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*args: Any, **kwargs: Any) -> Dict[str, Any]:
        raise AssertionError("no network call expected")

    monkeypatch.setattr(uw, "throttled_get_json", boom)
    assert uw.DataLoader().fetch(["0700.HK"], "2025-01-02", "2025-01-03") == {}
    assert uw.DataLoader().fetch(["AAPL.US"], "2025-01-02", "2025-01-03", interval="1W") == {}
    monkeypatch.setattr(uw, "_api_key", lambda: "")
    assert not uw.DataLoader().is_available()
    assert uw.DataLoader().fetch(["AAPL.US"], "2025-01-02", "2025-01-03") == {}


def test_us_symbols_follow_the_reordered_chain_head(monkeypatch: pytest.MonkeyPatch) -> None:
    from backtest.loaders import registry
    from src.market_data import detect_source

    assert detect_source("AAPL.US") == FALLBACK_CHAINS["us_equity"][0]
    reordered = ["unusualwhales"] + [s for s in FALLBACK_CHAINS["us_equity"] if s != "unusualwhales"]
    assert registry.is_valid_source_order("us_equity", reordered)
    monkeypatch.setitem(registry.FALLBACK_CHAINS, "us_equity", reordered)
    assert detect_source("AAPL.US") == "unusualwhales"
    assert detect_source("0700.HK") == "tencent"
