"""Offline tests for the option momentum study (Unusual Whales fork).

Synthetic chains priced with Black-Scholes stand in for UW slices, so every
number below can be checked by hand and no network call is made.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from backtest.options import monthly_straddles as ms
from backtest.options import option_momentum as om


def _ncdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def make_slice(spot: float, expiry: str, quote_date: str, vol: float = 0.3, *,
               strikes=None, spread: float = 0.04, oi: float = 100.0, extra_expiry: str | None = None) -> pd.DataFrame:
    """A chain slice with BS mids, symmetric spreads and BS deltas."""
    years = (pd.Timestamp(expiry) - pd.Timestamp(quote_date)).days / 365.0
    strikes = strikes if strikes is not None else [spot * k for k in (0.9, 0.95, 1.0, 1.05, 1.1)]
    rows = []
    for exp in [expiry] + ([extra_expiry] if extra_expiry else []):
        for k in strikes:
            d1 = (math.log(spot / k) + (ms.RISK_FREE + 0.5 * vol * vol) * years) / (vol * math.sqrt(years))
            d2 = d1 - vol * math.sqrt(years)
            call = spot * _ncdf(d1) - k * math.exp(-ms.RISK_FREE * years) * _ncdf(d2)
            put = k * math.exp(-ms.RISK_FREE * years) * _ncdf(-d2) - spot * _ncdf(-d1)
            for typ, mid, delta in (("c", call, _ncdf(d1)), ("p", put, _ncdf(d1) - 1.0)):
                rows.append({
                    "underlying_symbol": "TEST", "option_type": typ, "expiration": pd.Timestamp(exp),
                    "quote_date": pd.Timestamp(quote_date), "strike": round(k, 2),
                    "bid": max(mid - spread / 2, 0.0), "ask": mid + spread / 2, "delta": delta,
                    "underlying_price": float("nan"), "gamma": 0.0, "theta": 0.0, "vega": 0.0,
                    "implied_volatility": vol, "volume": 10.0, "open_interest": oi,
                })
    return pd.DataFrame(rows)


# --- calendar ---------------------------------------------------------------


def test_third_friday():
    assert ms.third_friday(2025, 1) == pd.Timestamp("2025-01-17")
    assert ms.third_friday(2026, 5) == pd.Timestamp("2026-05-15")


def test_planned_expirations_shift_holidays():
    days = om.planned_expirations("2025-04-01", "2026-06-30")
    assert pd.Timestamp("2025-04-17") in days  # Good Friday 2025-04-18
    assert pd.Timestamp("2026-06-18") in days  # Juneteenth 2026-06-19
    assert pd.Timestamp("2025-04-18") not in days


def test_monthly_expirations_use_last_session():
    sessions = pd.bdate_range("2025-03-01", "2025-05-31")
    sessions = sessions[sessions != pd.Timestamp("2025-04-18")]
    out = ms.monthly_expirations(sessions, "2025-03-01", "2025-05-31")
    assert out == [pd.Timestamp("2025-03-21"), pd.Timestamp("2025-04-17"), pd.Timestamp("2025-05-16")]


def test_call_plan_makes_no_calls(tmp_path, monkeypatch):
    monkeypatch.setenv("UW_OPTION_CHAIN_CACHE_DIR", str(tmp_path / "chains"))
    monkeypatch.setattr(ms.uw_chain, "cache_root", lambda: tmp_path / "chains")
    before = ms.CALLS_MADE["count"]
    plan = om.call_plan(["AAPL", "MSFT"], "2025-01-01", "2025-12-31")
    assert plan["holding_months"] == 11
    assert plan["slice_calls_needed"] == 22
    assert ms.CALLS_MADE["count"] == before


# --- straddle pricing -------------------------------------------------------


def test_split_factor_snaps_and_rejects():
    assert ms.split_factor(50.2, 100.0) == 0.5  # 2:1 split after the quote date
    assert ms.split_factor(100.0, 100.0) == 1
    assert ms.split_factor(130.0, 100.0) is None


def test_atm_straddle_matches_hand_math():
    entry, expiry = pd.Timestamp("2025-01-17"), pd.Timestamp("2025-02-21")
    slice_df = make_slice(100.0, "2025-02-21", "2025-01-17")
    closes = pd.Series({entry: 100.0, expiry: 112.0})
    rows = ms.straddle_rows("TEST", entry, expiry, slice_df, closes)
    atm = next(r for r in rows if r["spec"] == "atm")
    assert atm["status"] == "ok" and atm["strike"] == 100.0
    assert atm["split_factor"] == 1
    cost = (atm["call_bid"] + atm["call_ask"]) / 2 + (atm["put_bid"] + atm["put_ask"]) / 2
    assert atm["cost_mid_per_unit"] == pytest.approx(cost)
    assert atm["ret_mid"] == pytest.approx(12.0 / cost - 1.0)  # intrinsic 12 at the expiry close
    # Ask and bid values are the 1.0-at-mid cost of crossing the spread.
    assert atm["value_ask"] == pytest.approx((atm["call_ask"] + atm["put_ask"]) / cost)
    assert atm["value_bid"] == pytest.approx((atm["call_bid"] + atm["put_bid"]) / cost)
    assert not np.isnan(atm["iv_straddle"]) and atm["iv_straddle"] == pytest.approx(0.3, abs=0.02)


def test_zero_delta_weights_follow_the_paper():
    entry, expiry = pd.Timestamp("2025-01-17"), pd.Timestamp("2025-02-21")
    slice_df = make_slice(100.0, "2025-02-21", "2025-01-17")
    rows = ms.straddle_rows("TEST", entry, expiry, slice_df, pd.Series({entry: 100.0, expiry: 100.0}))
    zd = next(r for r in rows if r["spec"] == "zd")
    assert zd["status"] == "ok"
    # Contract ratio call:put = -delta_put : delta_call, so the position is delta-neutral.
    net_delta = zd["contracts_call"] * zd["call_delta"] + zd["contracts_put"] * zd["put_delta"]
    assert net_delta == pytest.approx(0.0, abs=1e-9)
    assert zd["w_call"] + zd["w_put"] == pytest.approx(1.0)


def test_other_expiries_are_ignored():
    entry, expiry = pd.Timestamp("2025-01-17"), pd.Timestamp("2025-02-21")
    good = make_slice(100.0, "2025-02-21", "2025-01-17")
    noisy = make_slice(100.0, "2025-02-21", "2025-01-17", extra_expiry="2025-03-21")
    closes = pd.Series({entry: 100.0, expiry: 105.0})
    a = next(r for r in ms.straddle_rows("TEST", entry, expiry, good, closes) if r["spec"] == "atm")
    b = next(r for r in ms.straddle_rows("TEST", entry, expiry, noisy, closes) if r["spec"] == "atm")
    assert a["ret_mid"] == pytest.approx(b["ret_mid"])


def test_split_between_quote_and_bars():
    entry, expiry = pd.Timestamp("2025-01-17"), pd.Timestamp("2025-02-21")
    slice_df = make_slice(200.0, "2025-02-21", "2025-01-17")  # pre-split strikes
    closes = pd.Series({entry: 100.0, expiry: 110.0})  # bars adjusted for a later 2:1 split
    atm = next(r for r in ms.straddle_rows("TEST", entry, expiry, slice_df, closes) if r["spec"] == "atm")
    assert atm["split_factor"] == 2 and atm["spot"] == 200.0 and atm["spot_exit"] == 220.0
    assert atm["strike"] == 200.0


def test_gap_rows_explain_why():
    entry, expiry = pd.Timestamp("2025-01-17"), pd.Timestamp("2025-02-21")
    empty = pd.DataFrame(columns=ms.uw_chain.CHAIN_COLUMNS)
    assert ms.straddle_rows("T", entry, expiry, empty, pd.Series(dtype=float))[0]["status"] == "no_quotes"
    no_oi = make_slice(100.0, "2025-02-21", "2025-01-17", oi=0.0)
    rows = ms.straddle_rows("T", entry, expiry, no_oi, pd.Series({entry: 100.0, expiry: 100.0}))
    assert {r["status"] for r in rows} == {"no_valid_pair"}
    wide = make_slice(100.0, "2025-02-21", "2025-01-17", spread=20.0)
    rows = ms.straddle_rows("T", entry, expiry, wide, pd.Series({entry: 100.0, expiry: 100.0}))
    assert {r["status"] for r in rows} == {"no_valid_pair"}


def test_load_slice_caches(tmp_path, monkeypatch):
    monkeypatch.setattr(ms.uw_chain, "cache_root", lambda: tmp_path / "chains")
    calls = []

    def fake(ticker, quote_date, expiry, key):
        calls.append((ticker, quote_date, expiry))
        return [{"option_symbol": "TEST250221C00100000", "nbbo_bid": 1.0, "nbbo_ask": 1.2, "delta": 0.5,
                 "open_interest": 10}]

    a = ms.load_slice("TEST", "2025-01-17", "2025-02-21", key="k", fetch_rows=fake)
    b = ms.load_slice("TEST", "2025-01-17", "2025-02-21", key="k", fetch_rows=fake)
    assert len(calls) == 1 and len(a) == len(b) == 1
    assert ms.is_cached("TEST", "2025-01-17", "2025-02-21")


# --- signal and portfolios --------------------------------------------------


def test_momentum_signal_lags():
    idx = [f"2025-{m:02d}-15" for m in range(1, 9)]
    returns = pd.DataFrame({"A": np.arange(8, dtype=float)}, index=idx)
    sig = om.momentum_signal(returns, 2, 4)
    # Row t averages rows t-4..t-2; the first full window is row 4.
    assert sig["A"].iloc[:4].isna().all()
    assert sig["A"].iloc[4] == pytest.approx(np.mean([0, 1, 2]))
    assert sig["A"].iloc[7] == pytest.approx(np.mean([3, 4, 5]))


def _panel(n_names: int, months: int, rng) -> pd.DataFrame:
    rows = []
    entries = [str(d.date()) for d in pd.date_range("2024-01-19", periods=months, freq="MS")]
    for i in range(n_names):
        skill = (i - n_names / 2) / n_names  # persistent per-name return level
        for e in entries:
            ret = skill * 0.2 + rng.normal(0, 0.05)
            rows.append({"ticker": f"T{i:02d}", "entry": e, "expiry": e, "spec": "atm", "status": "ok",
                         "ret_mid": ret, "payoff": 1.0 + ret, "value_ask": 1.02, "value_bid": 0.98,
                         "iv_straddle": 0.3, "strike": 100.0})
    return pd.DataFrame(rows)


def test_quintiles_pick_up_persistent_returns():
    panel = _panel(20, 18, np.random.default_rng(0))
    returns = om.return_matrix(panel, "atm")
    ports = om.quintile_portfolios(om.momentum_signal(returns, 2, 6), panel, "atm")
    assert len(ports) == 18 - 6 and (ports["n"] == 20).all()
    assert ports["ls_gross"].mean() > 0.1
    # Paying the spread costs money: net below half below gross.
    assert (ports["ls_net"] < ports["ls_half"]).all() and (ports["ls_half"] < ports["ls_gross"]).all()


def test_buy_and_sell_fill_math():
    rows = pd.DataFrame({"payoff": [1.5], "value_ask": [1.1], "value_bid": [0.9]})
    assert om._buy(rows, 1.0).iloc[0] == pytest.approx(1.5 / 1.1 - 1)
    assert om._sell(rows, 1.0).iloc[0] == pytest.approx(1 - 1.5 / 0.9)
    assert om._buy(rows, 0.0).iloc[0] == pytest.approx(0.5)


def test_too_few_names_gives_no_portfolio():
    panel = _panel(5, 12, np.random.default_rng(1))
    sig = om.momentum_signal(om.return_matrix(panel, "atm"), 1, 1)
    assert om.quintile_portfolios(sig, panel, "atm").empty


def test_newey_west_matches_plain_t_without_lags():
    x = [0.1, -0.05, 0.2, 0.0, 0.15, -0.1]
    arr = np.array(x)
    plain = arr.mean() / math.sqrt(((arr - arr.mean()) ** 2).mean() / len(arr))
    assert om.newey_west_t(x, lags=0) == pytest.approx(plain)


def test_audit_lines_are_readable():
    entry, expiry = pd.Timestamp("2025-01-17"), pd.Timestamp("2025-02-21")
    slice_df = make_slice(100.0, "2025-02-21", "2025-01-17")
    panel = pd.DataFrame(ms.straddle_rows("TEST", entry, expiry, slice_df, pd.Series({entry: 100.0, expiry: 90.0})))
    text = "\n".join(om.audit_lines(panel))
    assert "TEST 2025-01-17 -> 2025-02-21: strike 100" in text
    assert "payoff 10.00" in text
