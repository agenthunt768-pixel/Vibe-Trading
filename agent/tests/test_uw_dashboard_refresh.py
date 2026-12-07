"""Unusual Whales fork: on-demand Dashboard refresh (all HTTP faked)."""

from datetime import datetime, timezone

from src.uw_dashboard import refresh

NOW = datetime(2026, 12, 7, 10, 0, tzinfo=timezone.utc)  # Mon 05:00 ET -> session Fri 12-04


def fake_fetch(calls, fail_sector=None):
    def fetch(path, params):
        calls.append((path, dict(params)))
        if path == "/api/market/sector-etfs":
            return {"data": [{"ticker": "XLE", "close": "101", "prev_close": "100"}]}
        if path == "/api/screener/stocks":
            if params["sectors[]"] == fail_sector:
                raise RuntimeError("HTTP 500")
            if params["sectors[]"] != "Energy":
                return {"data": []}
            return {"data": [
                {"ticker": "XOM", "call_premium": "60000000", "put_premium": "20000000", "call_volume": 200000,
                 "put_volume": 28000, "avg_30_day_call_volume": "40000", "avg_30_day_put_volume": "20000",
                 "put_call_ratio": "0.14", "next_earnings_date": "2027-01-30", "bullish_premium": "1"},
                {"ticker": "CVX", "call_premium": "4000000", "put_premium": "2000000"},
            ]}
        if path == "/api/option-trades/flow-alerts":
            return {"data": [
                {"ticker": "XOM", "type": "call", "strike": "125", "expiry": "2027-02-19T00:00:00.000Z",
                 "created_at": "2026-12-04T14:55:00Z", "option_chain": "XOM270219C00125000",
                 "total_premium": "1700000", "total_ask_side_prem": "1600000", "total_bid_side_prem": "0",
                 "total_size": 5200, "volume_oi_ratio": "4.8", "underlying_price": "118", "has_sweep": True,
                 "alert_rule": "RepeatedHits"},
                {"ticker": "XOM", "type": "call", "strike": "125", "expiry": "2027-02-19T00:00:00.000Z",
                 "created_at": "2026-12-04T15:30:00Z", "option_chain": "XOM270219C00125000",
                 "total_premium": "400000", "total_ask_side_prem": "100000", "total_bid_side_prem": "300000",
                 "total_size": 1200, "volume_oi_ratio": "5.1", "underlying_price": "118.5", "has_sweep": False},
            ]}
        if path == "/api/news/headlines":
            assert params["ticker"] == "XOM"
            return {"data": [
                {"created_at": "2026-11-01T13:00:00Z", "source": "Business Wire", "headline": "Old XOM news",
                 "tickers": ["XOM"]},
                {"created_at": "2026-12-05T13:00:00Z", "source": "Business Wire", "headline": "ExxonMobil tender results",
                 "tickers": ["XOM"], "sentiment": "positive"},
                {"created_at": "2026-12-05T13:00:00Z", "source": "Business Wire", "headline": "ExxonMobil tender results",
                 "tickers": ["XOM"], "sentiment": "positive"},
                {"created_at": "2026-12-05T10:00:00Z", "source": "Blockchain News",
                 "headline": "ExxonMobil (XOM) Stock Price Prediction", "tickers": ["XOM"]},
            ]}
        raise AssertionError(path)
    return fetch


def test_session_date_skips_weekend_and_pre_open():
    assert refresh.session_date(NOW) == "2026-12-04"
    assert refresh.session_date(datetime(2026, 12, 7, 15, 0, tzinfo=timezone.utc)) == "2026-12-07"


def test_refresh_builds_snapshot_with_steps(tmp_path):
    calls = []
    run = refresh.RefreshRun()
    snap = refresh.run_refresh(run, fetch=fake_fetch(calls), directory=tmp_path, now=NOW)
    assert run.status == "done"
    assert all(s["status"] == "done" for s in run.steps)
    assert run.steps[-1]["label"] == "Saving snapshot"
    energy = next(s for s in snap["sectors"] if s["sector"] == "Energy")
    assert energy["etfChangePct"] == 1.0
    assert energy["callPremium"] == 64e6 and energy["putPremium"] == 22e6
    first, second = energy["activity"]
    assert first["side"] == "ask" and first["sweep"] and first["hitsToday"] == 2
    assert first["eventDate"] == "2027-01-30" and first["expiry"] == "2027-02-19" and first["time"] == "09:55"
    assert second["side"] == "bid"
    assert set(energy["tickerStats"]) == {"XOM"}
    assert energy["tickerStats"]["XOM"]["avgPutCallRatio30d"] == 0.5
    assert [h["source"] for h in energy["headlines"]] == ["Business Wire"]
    assert "sentiment" not in energy["headlines"][0]
    assert "bullish" not in (tmp_path / "snapshot.json").read_text()
    news_calls = [p for path, p in calls if path == "/api/news/headlines"]
    assert [p["ticker"] for p in news_calls] == ["XOM"]
    assert run.steps[-2]["label"] == "Energy: company news for XOM"
    alerts_call = next(p for path, p in calls if path == "/api/option-trades/flow-alerts")
    assert alerts_call["ticker_symbol"] == "XOM,CVX" and alerts_call["newer_than"] == "2026-12-04"
    assert alerts_call["order"] == "premium"
    assert refresh.load_snapshot(tmp_path)["asOfDate"] == "2026-12-04"


def test_failed_sector_is_partial_and_total_failure_keeps_last_snapshot(tmp_path):
    run = refresh.RefreshRun()
    refresh.run_refresh(run, fetch=fake_fetch([], fail_sector="Utilities"), directory=tmp_path, now=NOW)
    assert run.status == "partial" and "Utilities" in run.error
    before = (tmp_path / "snapshot.json").read_text()

    def down(path, params):
        raise RuntimeError("connection reset")

    run2 = refresh.RefreshRun()
    assert refresh.run_refresh(run2, fetch=down, directory=tmp_path, now=NOW) is None
    assert run2.status == "failed"
    assert (tmp_path / "snapshot.json").read_text() == before
