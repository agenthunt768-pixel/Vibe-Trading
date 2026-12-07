"""Unusual Whales fork: on-demand refresh for the web UI's sector Dashboard.

One run pulls live UW REST data step by step and saves a snapshot that the
Dashboard page reads. Nothing is scheduled: a run starts only when the user
clicks Refresh. Each step is recorded so the page can show what is happening.

UW REST calls per run (about 25, plus up to 55 news calls):
  * ``/api/market/sector-etfs`` once: sector ETF day change.
  * ``/api/screener/stocks?sectors[]=<sector>`` per sector (11): the sector's
    50 most active stocks by options volume, with call/put premium and volume,
    30-day averages, put/call ratio and next earnings date. Ranking within
    each sector (not market-wide) keeps sectors like Energy visible.
  * ``/api/option-trades/flow-alerts?ticker_symbol=<those 50>`` per sector
    (11): the session's flow alerts for those tickers.
  * ``/api/news/headlines?ticker=<t>`` for the 5 biggest-premium tickers on
    each card (up to 55 calls): the last 14 days, company news sources only.

Facts only: no bullish/bearish fields are copied into the snapshot (UW's
``bullish_premium``/``sentiment`` are dropped). A failed run keeps the last
good snapshot and records the error, so the page never goes blank.
"""

from __future__ import annotations

import json
import os
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional
from zoneinfo import ZoneInfo

Fetch = Callable[[str, Dict[str, Any]], Any]

SECTORS = [
    ("Technology", "XLK"),
    ("Communication Services", "XLC"),
    ("Consumer Cyclical", "XLY"),
    ("Consumer Defensive", "XLP"),
    ("Energy", "XLE"),
    ("Financial Services", "XLF"),
    ("Healthcare", "XLV"),
    ("Industrials", "XLI"),
    ("Basic Materials", "XLB"),
    ("Real Estate", "XLRE"),
    ("Utilities", "XLU"),
]

# Company-news sources (compared without spaces, case-insensitive). Matches
# frontend/src/components/dashboard/news.ts.
NEWS_SOURCES = {"businesswire", "prnewswire", "globenewswire", "secfilings", "marketnews"}
PREDICTION_WORDS = ("price prediction", "price target forecast")

ET = ZoneInfo("America/New_York")
SGT = ZoneInfo("Asia/Singapore")
TICKERS_PER_SECTOR = 50
ALERTS_PER_SECTOR = 200
ROWS_PER_SECTOR = 25
NEWS_TICKERS_PER_SECTOR = 5  # biggest-premium tickers on the card
NEWS_PER_TICKER = 20
NEWS_DAYS = 14
OUT_DIR_ENV = "VIBE_TRADING_UW_DASHBOARD_DIR"
DEFAULT_OUT_DIR = "~/.vibe-trading/uploads/dashboard"


def out_dir() -> Path:
    return Path(os.getenv(OUT_DIR_ENV, "").strip() or DEFAULT_OUT_DIR).expanduser()


def snapshot_path(directory: Optional[Path] = None) -> Path:
    return (directory or out_dir()) / "snapshot.json"


def default_fetch(path: str, params: Dict[str, Any]) -> Any:
    """UW REST GET with retries and backoff (shared with uw_oi_report)."""
    from src.tools.uw_oi_report_tool import default_fetch as uw_fetch

    return uw_fetch(path, params)


# ---------------------------------------------------------------- helpers

def _num(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _rows(payload: Any) -> List[Dict[str, Any]]:
    data = payload.get("data") if isinstance(payload, dict) else payload
    return [r for r in data if isinstance(r, dict)] if isinstance(data, list) else []


def session_date(now: datetime) -> str:
    """Latest US session that has started: today in New York after 9:30 on a
    weekday, otherwise the previous weekday (exchange holidays not handled)."""
    et = now.astimezone(ET)
    day = et.date()
    if et.weekday() >= 5 or (et.hour, et.minute) < (9, 30):
        day -= timedelta(days=1)
    while day.weekday() >= 5:
        day -= timedelta(days=1)
    return day.isoformat()


def _side(alert: Dict[str, Any]) -> str:
    total = _num(alert.get("total_premium"))
    if total <= 0:
        return "mid"
    if _num(alert.get("total_ask_side_prem")) / total >= 0.6:
        return "ask"
    if _num(alert.get("total_bid_side_prem")) / total >= 0.6:
        return "bid"
    return "mid"


def alert_to_row(alert: Dict[str, Any], hits: int, earnings: Optional[str]) -> Dict[str, Any]:
    created = str(alert.get("created_at") or "")
    try:
        hhmm = datetime.fromisoformat(created.replace("Z", "+00:00")).astimezone(ET).strftime("%H:%M")
    except ValueError:
        hhmm = created[11:16]
    row: Dict[str, Any] = {
        "time": hhmm,
        "ticker": str(alert.get("ticker") or ""),
        "optionType": "put" if str(alert.get("type")).lower() == "put" else "call",
        "strike": _num(alert.get("strike")),
        "expiry": str(alert.get("expiry") or "")[:10],
        "side": _side(alert),
        "premium": round(_num(alert.get("total_premium"))),
        "size": int(_num(alert.get("total_size"))),
        "volumeOiRatio": round(_num(alert.get("volume_oi_ratio")), 2),
        "spot": _num(alert.get("underlying_price")),
        "sweep": bool(alert.get("has_sweep")),
        "hitsToday": hits,
        "rule": str(alert.get("alert_rule") or ""),
    }
    if earnings:
        row["eventDate"] = earnings[:10]
    return row


def _iso_utc(value: str) -> str:
    """created_at normalised to a comparable UTC ISO string ('' if unparsable)."""
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc).isoformat()
    except ValueError:
        return ""


def _is_company_news(item: Dict[str, Any]) -> bool:
    source = str(item.get("source") or "").replace(" ", "").lower()
    text = str(item.get("headline") or "").lower()
    return source in NEWS_SOURCES and not any(w in text for w in PREDICTION_WORDS)


# ---------------------------------------------------------------- run state

class RefreshRun:
    """One refresh run and its step log (thread-safe)."""

    def __init__(self) -> None:
        self.id = uuid.uuid4().hex[:12]
        self.status = "running"
        self.started_at = time.time()
        self.finished_at: Optional[float] = None
        self.error: Optional[str] = None
        self.steps: List[Dict[str, Any]] = []
        self._lock = threading.Lock()

    def step(self, label: str) -> int:
        with self._lock:
            self.steps.append({"label": label, "status": "running", "detail": "", "started_at": time.time(), "ended_at": None})
            return len(self.steps) - 1

    def done(self, index: int, detail: str = "", status: str = "done") -> None:
        with self._lock:
            self.steps[index].update(status=status, detail=detail, ended_at=time.time())

    def finish(self, status: str, error: Optional[str] = None) -> None:
        with self._lock:
            self.status = status
            self.error = error
            self.finished_at = time.time()

    def to_dict(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "id": self.id, "status": self.status, "started_at": self.started_at,
                "finished_at": self.finished_at, "error": self.error,
                "steps": [dict(s) for s in self.steps],
            }


_current: Optional[RefreshRun] = None
_current_lock = threading.Lock()


def current_run() -> Optional[RefreshRun]:
    return _current


def start_refresh(fetch: Fetch = default_fetch, directory: Optional[Path] = None) -> RefreshRun:
    """Start a background run, or return the one already running."""
    global _current
    with _current_lock:
        if _current is not None and _current.status == "running":
            return _current
        run = RefreshRun()
        _current = run
    threading.Thread(target=run_refresh, args=(run,), kwargs={"fetch": fetch, "directory": directory}, daemon=True).start()
    return run


# ---------------------------------------------------------------- the run

def run_refresh(run: RefreshRun, fetch: Fetch = default_fetch, directory: Optional[Path] = None,
                now: Optional[datetime] = None) -> Optional[Dict[str, Any]]:
    """Pull every sector, then news; save the snapshot if any sector worked."""
    now = now or datetime.now(timezone.utc)
    day = session_date(now)
    sectors: List[Dict[str, Any]] = []
    failures: List[str] = []
    try:
        i = run.step(f"Session date: {day} (New York)")
        run.done(i, "Trades from this session")

        i = run.step("Sector ETFs: day change")
        etf_change: Dict[str, float] = {}
        try:
            for r in _rows(fetch("/api/market/sector-etfs", {})):
                close, prev = _num(r.get("close") or r.get("last")), _num(r.get("prev_close"))
                if prev:
                    etf_change[str(r.get("ticker"))] = round((close / prev - 1) * 100, 2)
            run.done(i, f"{len(etf_change)} ETFs")
        except Exception as exc:  # keep going; ETF change is optional
            run.done(i, f"skipped: {exc}", status="failed")

        ticker_sector: Dict[str, str] = {}
        for name, etf in SECTORS:
            i = run.step(f"{name}: most active stocks")
            try:
                screener = _rows(fetch("/api/screener/stocks", {
                    "sectors[]": name, "issue_types[]": "Common Stock", "limit": TICKERS_PER_SECTOR,
                }))
            except Exception as exc:
                run.done(i, str(exc), status="failed")
                failures.append(name)
                continue
            tickers = [str(r.get("ticker")) for r in screener if r.get("ticker")]
            run.done(i, f"{len(tickers)} stocks")
            for t in tickers:
                ticker_sector[t] = name

            call_prem = sum(_num(r.get("call_premium")) for r in screener)
            put_prem = sum(_num(r.get("put_premium")) for r in screener)
            stats: Dict[str, Dict[str, Any]] = {}
            earnings: Dict[str, str] = {}
            for r in screener:
                t = str(r.get("ticker"))
                avg_c, avg_p = _num(r.get("avg_30_day_call_volume")), _num(r.get("avg_30_day_put_volume"))
                stats[t] = {
                    "optionsVolume": _num(r.get("call_volume")) + _num(r.get("put_volume")),
                    "avgOptionsVolume30d": avg_c + avg_p,
                    "putCallRatio": round(_num(r.get("put_call_ratio")), 2),
                    "avgPutCallRatio30d": round(avg_p / avg_c, 2) if avg_c else 0,
                    "darkPoolPremium": 0,
                }
                if r.get("next_earnings_date"):
                    earnings[t] = str(r.get("next_earnings_date"))

            i = run.step(f"{name}: unusual trades (flow alerts)")
            rows: List[Dict[str, Any]] = []
            try:
                alerts = _rows(fetch("/api/option-trades/flow-alerts", {
                    "ticker_symbol": ",".join(tickers), "newer_than": day,
                    "older_than": (datetime.fromisoformat(day) + timedelta(days=1)).date().isoformat(),
                    "limit": ALERTS_PER_SECTOR, "order": "premium",
                })) if tickers else []
                hits: Dict[str, int] = {}
                for a in alerts:
                    hits[str(a.get("option_chain"))] = hits.get(str(a.get("option_chain")), 0) + 1
                alerts.sort(key=lambda a: _num(a.get("total_premium")), reverse=True)
                rows = [alert_to_row(a, hits[str(a.get("option_chain"))], earnings.get(str(a.get("ticker"))))
                        for a in alerts[:ROWS_PER_SECTOR]]
                rows.sort(key=lambda r: r["time"])
                run.done(i, f"{len(alerts)} alerts, showing {len(rows)}")
            except Exception as exc:
                run.done(i, str(exc), status="failed")
                failures.append(name)

            used = {r["ticker"] for r in rows}
            sectors.append({
                "sector": name, "etf": etf, "etfChangePct": etf_change.get(etf, 0.0),
                "callPremium": call_prem, "putPremium": put_prem, "activity": rows, "headlines": [],
                "tickerStats": {t: s for t, s in stats.items() if t in used},
            })

        cutoff = (now - timedelta(days=NEWS_DAYS)).isoformat()
        for s in sectors:
            tickers: List[str] = []
            for r in sorted(s["activity"], key=lambda r: r["premium"], reverse=True):
                if r["ticker"] not in tickers:
                    tickers.append(r["ticker"])
            tickers = tickers[:NEWS_TICKERS_PER_SECTOR]
            if not tickers:
                continue
            i = run.step(f"{s['sector']}: company news for {', '.join(tickers)}")
            seen: set = set()
            items_kept: List[Dict[str, Any]] = []
            errors = 0
            for t in tickers:
                try:
                    items = _rows(fetch("/api/news/headlines", {"ticker": t, "limit": NEWS_PER_TICKER}))
                except Exception:
                    errors += 1
                    continue
                for item in items:
                    created = str(item.get("created_at") or "")
                    key = (created, str(item.get("headline") or ""))
                    if key in seen or not _is_company_news(item) or _iso_utc(created) < cutoff:
                        continue
                    seen.add(key)
                    items_kept.append({
                        "createdAt": created, "source": str(item.get("source") or ""),
                        "headline": str(item.get("headline") or ""),
                        "tickers": [str(x) for x in (item.get("tickers") or [])] or [t],
                    })
            s["headlines"] = sorted(items_kept, key=lambda h: h["createdAt"], reverse=True)[:10]
            detail = f"{len(s['headlines'])} headlines"
            if errors:
                detail += f", {errors} ticker(s) failed"
            run.done(i, detail, status="failed" if errors == len(tickers) else "done")

        ok = [s for s in sectors if s["sector"] not in failures]
        if not ok:
            raise RuntimeError("no sector could be loaded")

        i = run.step("Saving snapshot")
        snapshot = {
            "asOf": now.astimezone(SGT).strftime("%Y-%m-%d %H:%M SGT"),
            "asOfDate": day,
            "generatedAt": now.isoformat(),
            "sectors": sectors,
            "failedSectors": failures,
        }
        path = snapshot_path(directory)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(snapshot), encoding="utf-8")
        os.replace(tmp, path)
        run.done(i, f"{sum(len(s['activity']) for s in sectors)} trades in {len(ok)} sectors")
        run.finish("partial" if failures else "done", f"failed: {', '.join(failures)}" if failures else None)
        return snapshot
    except Exception as exc:
        run.finish("failed", str(exc))
        return None


def load_snapshot(directory: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    path = snapshot_path(directory)
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))
