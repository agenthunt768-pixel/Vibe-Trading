"""Unusual Whales fork: uw_oi_report builds the new-OI review in code."""

from __future__ import annotations

import json

import pytest

from src.tools import uw_oi_report_tool as m

D, NEXT = "2026-12-03", "2026-12-04"


def _hist(symbol_rows):
    return {"chains": symbol_rows}


def _day(date, oi, vol, ask, bid, mid, delta, nb, na, avg, close):
    row = {"date": f"{date}T00:00:00.000Z", "open_interest": oi, "volume": vol, "ask_volume": ask,
           "bid_volume": bid, "mid_volume": mid, "nbbo_bid": nb, "nbbo_ask": na,
           "avg_price": avg, "underlying_close": close, "implied_volatility": "0.35"}
    if delta is not None:
        row["delta"] = delta
    return row


MSFT_505 = [
    _day("2026-12-04", 23432, 23724, 236, 23417, 71, 0.2809, 11.30, 11.50, 12.83, 450.0),
    _day("2026-12-03", 368, 23260, 22989, 234, 37, 0.353, 16.40, 16.60, 16.33, 467.11),
    _day("2026-12-02", 352, 21, 9, 11, 1, 0.406, 20.0, 20.5, 20.1, 476.54),
    _day("2026-12-01", 361, 108, 76, 30, 2, 0.404, 21.0, 21.6, 21.2, 475.46),
    _day("2026-11-30", 337, 47, 11, 34, 2, 0.451, 22.0, 22.4, 22.1, 470.0),
]


def _market_row(sym, occ, added, prem):
    return {"underlying_symbol": sym, "option_symbol": occ, "oi_diff_plain": added,
            "prev_total_premium": prem, "last_date": f"{D}T00:00:00.000Z",
            "curr_date": f"{NEXT}T00:00:00.000Z", "stock_price": "450", "next_earnings_date": "2027-01-27"}


MARKET = [
    _market_row("MSFT", "MSFT270219C00505000", 23064, 37988825),
    _market_row("MSFT", "MSFT270219C00610000", 22850, 2000000),
    _market_row("SPY", "SPY261218P00600000", 90000, 99999999),
    _market_row("NU", "NU261218C00013500", 67579, 1000000),
]


def fake_fetch(path, params):
    if path == "/api/market/oi-change":
        return {"data": MARKET}
    if path == "/api/stock/MSFT/oi-change":
        return {"data": MARKET[:2]}
    if path == "/api/stock/MSFT/options-volume":
        return {"data": [{"date": "2026-12-03", "call_volume_ask_side": 149953, "call_volume_bid_side": 163463,
                          "put_volume_ask_side": 62858, "put_volume_bid_side": 66371,
                          "net_call_premium": "-5000000", "net_put_premium": "7000000"}]}
    if path == "/api/option-contract/MSFT270219C00505000/historic":
        return _hist(MSFT_505)
    if path == "/api/option-contract/MSFT270219C00610000/historic":
        return _hist([])
    raise AssertionError(path)


def test_parse_occ() -> None:
    occ = m.parse_occ("MSFT270219C00505000")
    assert occ == {"root": "MSFT", "expiry": "2027-02-19", "cp": "C", "strike": 505.0, "label": "505C"}
    assert m.parse_occ("NU261218C00013500")["label"] == "13.5C"


def test_day_rows_oi_added_and_split() -> None:
    rows = m.day_rows(MSFT_505, D, NEXT)
    assert [r["tag"] for r in rows] == ["D-2", "D-1", "D", "NEXT"]
    d = rows[2]
    assert d["oi_start"] == 368 and d["oi_added"] == 23064
    assert round(d["buyers"]) == round(23064 * 22989 / (22989 + 234))
    assert d["net_delta"] == pytest.approx((22989 - 234) * 0.353 * 100)
    assert rows[1]["oi_added"] == 16 and rows[0]["oi_added"] == -9
    assert rows[0]["split_note"] == "net closed"
    assert rows[3]["pending"] and rows[3]["oi_start"] == 23432


def test_pick_tickers_drops_etfs_and_singletons() -> None:
    picked, excluded = m.pick_tickers(MARKET, 5, 1000)
    assert [p["ticker"] for p in picked] == ["MSFT"]
    assert "SPY" in excluded


def test_scan_and_render(tmp_path) -> None:
    scan = m.run_scan(fetch=fake_fetch, directory=tmp_path, strikes_per_ticker=2)
    assert scan["d"] == D and scan["next"] == NEXT and scan["d_minus_2"] == "2026-12-01"
    md = m.render_ticker(scan["tickers"][0], json.loads((tmp_path / "scan.json").read_text()))
    assert md.index("#### Exp 2027-02-19") < md.index("##### 505C") < md.index("##### 610C")
    assert "| Thu Dec 3 | 368 | +23,064 | 23,260 (22,989 / 234 / 37) | ~22,830 | ~230 | 0.35 |" in md
    assert "| Fri Dec 4 (pending) | 23,432 | pending |" in md
    assert "$20 (1.2%)" in md and "$1,633 · $38.0M" in md
    assert "no contract history retrieved" in md
    header, footer = m.render_header(scan), m.render_footer(scan)
    assert header.startswith("D = Thu Dec 3 · NEXT Fri Dec 4")
    assert "first run" in header
    assert footer.rstrip().endswith("- MSFT: WATCH - new OI 45,914 on 2026-12-03")
    for text in (md, header, footer):
        assert "bullish" not in text.lower() and "bearish" not in text.lower()
    history = json.loads((tmp_path / "history.json").read_text())
    assert history == {"next": NEXT, "d": D, "tickers": [{"ticker": "MSFT", "new_oi": 45914, "days": 1}]}


def test_rerun_guard_and_force(tmp_path) -> None:
    m.run_scan(fetch=fake_fetch, directory=tmp_path)
    assert m.run_scan(fetch=fake_fetch, directory=tmp_path).get("already_done")
    forced = m.run_scan(fetch=fake_fetch, directory=tmp_path, force=True)
    assert forced["forced"] and forced["tickers"][0]["days"] == 1
    assert "forced rerun" in m.render_header(forced)


def test_next_session_counts_streak(tmp_path) -> None:
    (tmp_path / "history.json").write_text(json.dumps(
        {"next": "2026-12-03", "d": "2026-12-02", "tickers": [{"ticker": "MSFT", "new_oi": 1, "days": 1}]}))
    scan = m.run_scan(fetch=fake_fetch, directory=tmp_path)
    assert scan["tickers"][0]["repeat"] == "day 2 in a row"


def test_tool_actions(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv(m.OUT_DIR_ENV, str(tmp_path))
    monkeypatch.setattr(m, "default_fetch", fake_fetch)
    monkeypatch.setattr(m.run_scan, "__kwdefaults__", {**m.run_scan.__kwdefaults__, "fetch": fake_fetch})
    tool = m.UwOiReportTool()
    out = json.loads(tool.execute(action="scan"))
    assert out["status"] == "ok" and out["tickers"] == ["MSFT"]
    section = json.loads(tool.execute(action="ticker", ticker="MSFT"))
    assert section["markdown"].startswith("### MSFT")
    assert len(section["markdown"]) < 10_000
    assert json.loads(tool.execute(action="scan"))["status"] == "already_done"


def test_bs_delta_used_when_history_has_no_delta() -> None:
    occ = m.parse_occ("MSFT270219C00505000")
    row = _day("2026-12-03", 368, 100, 60, 40, 0, None, 1.0, 1.1, 1.0, 467.11)
    out = m._summarise(row, "D", 368, 10, occ=occ)
    assert 0.2 < out["delta"] < 0.5
    put = m.bs_delta("P", 467.11, 505, 0.35, "2026-12-03", "2027-02-19")
    assert put == pytest.approx(out["delta"] - 1)


def test_crossed_and_no_bid_quotes() -> None:
    base = {"avg_price": 1.0, "volume": 10}
    assert m._cost_cells({**base, "nbbo_bid": 8.50, "nbbo_ask": 8.45})[1] == "n/a (crossed)"
    assert m._cost_cells({**base, "nbbo_bid": 0.0, "nbbo_ask": 0.02})[1] == "n/a (no bid)"


def test_expiry_day_delta_and_locked_quote() -> None:
    assert m.bs_delta("C", 138.81, 150, 3.0, "2026-12-04", "2026-12-04") == 0.0
    assert m.bs_delta("C", 160.0, 150, 3.0, "2026-12-04", "2026-12-04") == 1.0
    assert m.bs_delta("P", 138.81, 150, 3.0, "2026-12-04", "2026-12-04") == -1.0
    assert m._cost_cells({"avg_price": 1.0, "volume": 1, "nbbo_bid": 1.04, "nbbo_ask": 1.04})[1] == "$0 (locked)"


def test_zero_added_is_no_change() -> None:
    assert m.split_new_oi(0, 10, 5)[2] == "no change"
    assert m.split_new_oi(-5, 10, 5)[2] == "net closed"


def test_identity_gate_skips_report_tool() -> None:
    from src.agent import instrument_identity as ii
    assert "uw_oi_report" in ii.UW_LOCAL_TOOLS
