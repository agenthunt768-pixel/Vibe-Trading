"""Tests for the Optopsy options backtest add-on (Unusual Whales fork).

No test reaches the live UW API: chain rows come from a synthetic fetcher and
closes from a stub. The simulation tests skip when Optopsy (optional add-on)
is not installed; the rest run everywhere.
"""

from __future__ import annotations

import asyncio
import csv
import json
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd
import pytest

from backtest.options import runner, uw_chain

SESSIONS = [d.strftime("%Y-%m-%d") for d in pd.bdate_range("2026-03-02", "2026-03-20")]
EXPIRIES = ["2026-03-06", "2026-03-13", "2026-03-20"]
SPOT = 100.0


def _occ(ticker: str, expiry: str, cp: str, strike: float) -> str:
    return f"{ticker}{pd.Timestamp(expiry).strftime('%y%m%d')}{cp}{int(round(strike * 1000)):08d}"


def _fake_rows(ticker: str, quote_date: str, key: str) -> List[Dict[str, Any]]:
    """A flat market at 100: puts decay to zero by expiry."""
    del key
    rows: List[Dict[str, Any]] = []
    today = pd.Timestamp(quote_date)
    for expiry in EXPIRIES:
        dte = (pd.Timestamp(expiry) - today).days
        if dte < 0:
            continue
        for strike in (94.0, 96.0, 98.0, 100.0, 102.0, 104.0, 106.0):
            for cp in ("C", "P"):
                itm = (SPOT - strike) if cp == "C" else (strike - SPOT)
                time_value = 0.15 * dte if abs(strike - SPOT) <= 4 else 0.0
                mid = max(itm, 0.0) + time_value + 0.05
                moneyness = (SPOT - strike) / 10.0
                delta = min(max(0.5 + moneyness, 0.02), 0.98)
                rows.append(
                    {
                        "option_symbol": _occ(ticker, expiry, cp, strike),
                        "nbbo_bid": f"{max(mid - 0.05, 0.0):.2f}",
                        "nbbo_ask": f"{mid + 0.05:.2f}",
                        "delta": delta if cp == "C" else delta - 1.0,
                        "gamma": 0.01,
                        "theta": -0.02,
                        "vega": 0.05,
                        "implied_volatility": "0.2",
                        "volume": 10,
                        "open_interest": 100,
                    }
                )
    return rows


def _fake_closes(code: str, start: str, end: str) -> pd.Series:
    del code
    days = [d for d in SESSIONS if start <= d <= end]
    return pd.Series(SPOT, index=pd.DatetimeIndex(pd.to_datetime(days)))


def _chain_loader(ticker: str, sessions, **kwargs: Any) -> pd.DataFrame:
    kwargs.pop("fetch_rows", None)
    return uw_chain.load_chain(ticker, sessions, use_cache=False, fetch_rows=_fake_rows, **kwargs)


def _write_config(run_dir: Path, **overrides: Any) -> None:
    config = {
        "underlying": "TEST.US",
        "start_date": SESSIONS[0],
        "end_date": SESSIONS[-1],
        "strategy": "short_puts",
        "params": {
            "max_entry_dte": 7,
            "exit_dte": 0,
            "leg1_delta": {"target": 0.3, "min": 0.1, "max": 0.5},
        },
        "capital": 10_000,
        "quantity": 1,
        "max_positions": 1,
    }
    config.update(overrides)
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "config.json").write_text(json.dumps(config), encoding="utf-8")


# ---------------------------------------------------------------------------
# Chain mapping (no Optopsy needed)
# ---------------------------------------------------------------------------


def test_parse_occ() -> None:
    parsed = uw_chain.parse_occ("GLD261218C00330000")
    assert parsed == {
        "root": "GLD",
        "expiration": pd.Timestamp("2026-12-18"),
        "option_type": "c",
        "strike": 330.0,
    }
    assert uw_chain.parse_occ("SPXW261218P05900500")["strike"] == 5900.5
    assert uw_chain.parse_occ("not-a-symbol") is None


def test_rows_to_frame_maps_and_filters() -> None:
    rows = [
        {"option_symbol": "GLD261218P00315000", "nbbo_bid": "1.61", "nbbo_ask": "1.68", "delta": -0.15, "volume": 5},
        {"option_symbol": "GLD261218C00350000", "nbbo_bid": None, "nbbo_ask": "2.71", "delta": 0.24},
        {"option_symbol": "garbage", "nbbo_bid": "1", "nbbo_ask": "1", "delta": 0.5},
    ]
    frame = uw_chain.rows_to_frame(rows, "GLD", "2026-11-20")
    assert list(frame.columns) == uw_chain.CHAIN_COLUMNS
    assert len(frame) == 1
    row = frame.iloc[0]
    assert (row["option_type"], row["strike"], row["bid"], row["ask"]) == ("p", 315.0, 1.61, 1.68)
    assert row["quote_date"] == pd.Timestamp("2026-11-20")


def test_load_chain_caches_finished_days(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(uw_chain.CACHE_DIR_ENV, str(tmp_path))
    calls: List[str] = []

    def fetch(ticker: str, day: str, key: str) -> List[Dict[str, Any]]:
        calls.append(day)
        return _fake_rows(ticker, day, key)

    days = SESSIONS[:3]
    first = uw_chain.load_chain("TEST.US", days, max_dte=7, fetch_rows=fetch)
    second = uw_chain.load_chain("TEST", days, max_dte=7, fetch_rows=fetch)
    assert calls == days
    assert (tmp_path / "TEST" / f"{days[0]}.csv.gz").is_file()
    pd.testing.assert_frame_equal(first, second)
    assert ((first["expiration"] - first["quote_date"]).dt.days <= 7).all()


def test_parse_config_defaults_and_errors() -> None:
    settings = runner.parse_config(
        {"codes": ["gld"], "start_date": "2026-01-02", "end_date": "2026-02-02", "strategy": "short_puts",
         "commission_per_contract": 0.65}
    )
    assert settings["code"] == "GLD.US" and settings["ticker"] == "GLD"
    assert settings["params"]["max_entry_dte"] == runner.DEFAULT_MAX_ENTRY_DTE
    assert settings["params"]["commission"] == 0.65
    assert settings["max_dte"] == runner.DEFAULT_MAX_ENTRY_DTE
    with pytest.raises(runner.OptionsBacktestError):
        runner.parse_config({"underlying": "GLD", "start_date": "2026-02-02", "end_date": "2026-01-02",
                             "strategy": "short_puts"})
    with pytest.raises(runner.OptionsBacktestError):
        runner.parse_config({"underlying": "GLD", "start_date": "2026-01-02", "end_date": "2026-02-02"})


def test_daily_equity_books_pnl_on_exit() -> None:
    log = pd.DataFrame(
        {"exit_date": pd.to_datetime(["2026-03-06", "2026-03-13"]), "realized_pnl": [50.0, -20.0]}
    )
    equity = runner.daily_equity(log, SESSIONS[:10], 1000.0)
    assert equity.loc["2026-03-05"] == 1000.0
    assert equity.loc["2026-03-06"] == 1050.0
    assert equity.loc["2026-03-13"] == 1030.0


def test_tool_reports_install_steps_without_optopsy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from src.tools import options_backtest_tool as tool

    monkeypatch.setattr(runner, "optopsy_available", lambda: False)
    monkeypatch.setattr(tool, "safe_run_dir", lambda p: Path(p))
    out = json.loads(tool.run_options_backtest_tool(str(tmp_path)))
    assert out["status"] == "error"
    assert "install_options_addon.sh" in out["error"]


def test_mcp_registers_options_backtest() -> None:
    import mcp_server

    names = {t.name for t in asyncio.run(mcp_server.mcp.list_tools())}
    assert "options_backtest" in names


# ---------------------------------------------------------------------------
# Full simulation (needs the optional Optopsy add-on)
# ---------------------------------------------------------------------------


def test_run_writes_ui_artifacts(tmp_path: Path) -> None:
    pytest.importorskip("optopsy")
    run_dir = tmp_path / "opt-run"
    _write_config(run_dir)

    result = runner.run_options_backtest(run_dir, chain_loader=_chain_loader, closes_loader=_fake_closes)

    assert result["metrics"]["trade_count"] >= 1
    artifacts = run_dir / "artifacts"
    with (artifacts / "equity.csv").open() as handle:
        equity_rows = list(csv.DictReader(handle))
    assert list(equity_rows[0])[:4] == ["timestamp", "ret", "equity", "drawdown"]
    assert len(equity_rows) == len(SESSIONS)
    with (artifacts / "trades.csv").open() as handle:
        trades = list(csv.DictReader(handle))
    assert list(trades[0]) == runner.TRADES_COLUMNS
    assert {row["event"] for row in trades} == {"entry", "exit"}
    assert trades[0]["side"] == "sell"  # short puts open for a credit
    with (artifacts / "metrics.csv").open() as handle:
        metrics = next(csv.DictReader(handle))
    for key in ("final_value", "total_return", "annual_return", "max_drawdown", "sharpe", "win_rate", "trade_count"):
        assert metrics[key] != ""
    req = json.loads((run_dir / "req.json").read_text())
    assert req["context"]["codes"] == ["TEST.US"]

    # The UI's own loader accepts the metrics.
    from src.api.run_artifacts import load_backtest_metrics

    assert load_backtest_metrics(run_dir) is not None


def test_unknown_strategy_is_rejected(tmp_path: Path) -> None:
    pytest.importorskip("optopsy")
    run_dir = tmp_path / "bad"
    _write_config(run_dir, strategy="moon_shot")
    with pytest.raises(runner.OptionsBacktestError, match="unknown Optopsy strategy"):
        runner.run_options_backtest(run_dir, chain_loader=_chain_loader, closes_loader=_fake_closes)
