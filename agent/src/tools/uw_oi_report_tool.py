"""New open interest review report on Unusual Whales data (UW fork).

[Unusual Whales fork] Builds Hunter's daily "where was new open interest
opened" report in code, so the small agent model only has to call this tool
and paste its markdown. Two actions:

* ``scan``: one market-wide OI-change call picks the top tickers (ETFs and
  indices dropped), then per ticker one OI-change call picks the strikes with
  the most OI added, one options-volume call gives the ticker's daily side
  split, and one contract-history call per strike gives D-2, D-1, D and NEXT.
  Everything is saved under ``~/.vibe-trading/uploads/oi-opps/``. Returns the
  header, the ticker list and the footer (notes, data gaps, verdict).
* ``ticker``: renders one ticker's section from the saved scan (no network):
  ticker days table, then ``#### Exp`` > ``##### strike`` > history table.

Fields only: no bullish/bearish labels. Buyer/writer split and net delta are
estimates from ask vs bid volume. REST endpoints (UW public API):
``/api/market/oi-change``, ``/api/stock/{t}/oi-change``,
``/api/stock/{t}/options-volume``, ``/api/option-contract/{id}/historic``.
"""

from __future__ import annotations

import json
import math
import os
import re
import time
from datetime import date as _date
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from src.agent.tools import BaseTool

BASE_URL = "https://api.unusualwhales.com"
HOST_KEY = "unusualwhales"
MIN_INTERVAL_ENV = "VIBE_TRADING_UNUSUALWHALES_MIN_INTERVAL"
DEFAULT_MIN_INTERVAL_S = 0.5
RETRIES = 3
OUT_DIR_ENV = "VIBE_TRADING_OI_REPORT_DIR"
DEFAULT_OUT_DIR = "~/.vibe-trading/uploads/oi-opps"

EXCLUDED = {
    "SPX", "SPXW", "XSP", "NDX", "NDXP", "RUT", "RUTW", "VIX", "VIXW", "SPY", "QQQ",
    "IWM", "DIA", "TLT", "HYG", "LQD", "GLD", "SLV", "USO", "UNG", "XLE", "XLF",
    "XLK", "XLV", "XLI", "XLY", "XLP", "XLU", "XLB", "XLRE", "XLC", "SMH", "SOXL",
    "SOXS", "TQQQ", "SQQQ", "ARKK", "KRE", "XBI", "EEM", "EFA", "FXI", "KWEB",
    "GDX", "GDXJ", "IBIT", "ETHA", "IEF", "IEI", "SHY", "TBT", "TMF", "BITO",
    "UVXY", "VXX", "SVXY", "SPXL", "SPXS", "SPXU", "UPRO", "TNA", "TZA", "LABU",
    "LABD", "NVDL", "TSLL", "MSTU", "MSTX", "CONL", "EWZ", "EWJ", "XOP", "XHB",
    "XRT", "JETS", "ITB", "VNQ", "IYR", "BND", "AGG", "SCHD", "VOO", "VTI",
}

_OCC_RE = re.compile(r"^(?P<root>[A-Z0-9.]+?)(?P<ymd>\d{6})(?P<cp>[CP])(?P<strike>\d{8})$")
_WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")

Fetch = Callable[[str, Dict[str, Any]], Any]


class UwReportError(RuntimeError):
    """A UW request failed in a way the report cannot work around."""


# --------------------------------------------------------------------------- numbers


def _num(value: Any) -> Optional[float]:
    if value is None or isinstance(value, bool):
        return None
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    return out if out == out else None


def _int(value: Any) -> Optional[int]:
    out = _num(value)
    return None if out is None else int(round(out))


def _commas(value: Optional[float]) -> str:
    return "n/a" if value is None else f"{int(round(value)):,}"


def _signed(value: Optional[float]) -> str:
    if value is None:
        return "n/a"
    rounded = int(round(value))
    return f"+{rounded:,}" if rounded > 0 else f"{rounded:,}"


def _round_to(value: float, step: int) -> int:
    return int(round(value / step)) * step


def _money(value: Optional[float]) -> str:
    if value is None:
        return "n/a"
    sign = "-" if value < 0 else ""
    v = abs(value)
    if v >= 1e9:
        return f"{sign}${v / 1e9:.2f}B"
    if v >= 1e6:
        return f"{sign}${v / 1e6:.1f}M"
    if v >= 1e4:
        return f"{sign}${v / 1e3:.0f}K"
    return f"{sign}${v:,.0f}"


def _day_label(iso: Optional[str]) -> str:
    if not iso:
        return "n/a"
    try:
        d = _date.fromisoformat(iso[:10])
    except ValueError:
        return iso[:10]
    return f"{_WEEKDAYS[d.weekday()]} {_MONTHS[d.month - 1]} {d.day}"


def parse_occ(symbol: str) -> Optional[Dict[str, Any]]:
    """Split an OCC option symbol into root, expiry, type and strike."""
    match = _OCC_RE.match(str(symbol or "").strip().upper())
    if not match:
        return None
    ymd = match.group("ymd")
    strike = int(match.group("strike")) / 1000.0
    return {
        "root": match.group("root"),
        "expiry": f"20{ymd[:2]}-{ymd[2:4]}-{ymd[4:]}",
        "cp": match.group("cp"),
        "strike": strike,
        "label": f"{strike:g}{match.group('cp')}",
    }


# --------------------------------------------------------------------------- compute

RISK_FREE = 0.04


def bs_delta(cp: str, spot: Optional[float], strike: float, iv: Optional[float],
             day: str, expiry: str) -> Optional[float]:
    """Black-Scholes delta from UW's implied volatility and the day's close.

    UW's contract history has no delta column, so delta is derived from the
    row's ``implied_volatility`` and ``underlying_close`` (no dividends, 4%
    rate, at least half a day to expiry).
    """
    if spot is None or iv is None or spot <= 0 or iv <= 0 or strike <= 0:
        return None
    try:
        days = (_date.fromisoformat(expiry) - _date.fromisoformat(day[:10])).days
    except ValueError:
        return None
    if days <= 0:
        # Expiry day: the option settles on moneyness, so its delta is 0 or +/-1.
        itm = spot > strike if cp == "C" else spot < strike
        return (1.0 if cp == "C" else -1.0) if itm else 0.0
    t = days / 365.0
    d1 = (math.log(spot / strike) + (RISK_FREE + iv * iv / 2) * t) / (iv * math.sqrt(t))
    n = 0.5 * (1 + math.erf(d1 / math.sqrt(2)))
    return n if cp == "C" else n - 1


def split_new_oi(added: Optional[float], ask: Optional[float], bid: Optional[float]):
    """Buyers/writers estimate for OI added, from ask vs bid volume."""
    if added is None:
        return None, None, "n/a"
    if added == 0:
        return None, None, "no change"
    if added < 0:
        return None, None, "net closed"
    sided = (ask or 0) + (bid or 0)
    if sided <= 0:
        return None, None, "no sided volume"
    buyers = added * (ask or 0) / sided
    return buyers, added - buyers, ""


def day_rows(history: List[Dict[str, Any]], d: str, next_day: str,
             occ: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """D-2, D-1, D and NEXT rows for one contract from its daily history.

    A history row's ``open_interest`` is the OI at the start of that day, so
    the OI added on day X is the next row's OI minus row X's OI.
    """
    rows = sorted(
        (r for r in history if isinstance(r, dict) and r.get("date")),
        key=lambda r: str(r["date"])[:10],
    )
    dates = [str(r["date"])[:10] for r in rows]
    if d not in dates:
        return []
    idx = dates.index(d)
    out: List[Dict[str, Any]] = []
    for offset, tag in ((-2, "D-2"), (-1, "D-1"), (0, "D")):
        i = idx + offset
        if i < 0:
            continue
        row = rows[i]
        nxt = rows[i + 1] if i + 1 < len(rows) else None
        oi_start = _num(row.get("open_interest"))
        oi_next = _num(nxt.get("open_interest")) if nxt else None
        added = oi_next - oi_start if (oi_start is not None and oi_next is not None) else None
        out.append(_summarise(row, tag, oi_start, added, occ=occ))
    if idx + 1 < len(rows) and dates[idx + 1] == next_day:
        row = rows[idx + 1]
        out.append(_summarise(row, "NEXT", _num(row.get("open_interest")), None, pending=True, occ=occ))
    return out


def _summarise(row: Dict[str, Any], tag: str, oi_start, added, pending: bool = False,
               occ: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    ask = _num(row.get("ask_volume"))
    bid = _num(row.get("bid_volume"))
    mid = _num(row.get("mid_volume"))
    volume = _num(row.get("volume"))
    delta = _num(row.get("delta"))
    if delta is None and occ:
        delta = bs_delta(occ["cp"], _num(row.get("underlying_close")), occ["strike"],
                         _num(row.get("implied_volatility")), str(row.get("date")), occ["expiry"])
    buyers, writers, note = (None, None, "pending") if pending else split_new_oi(added, ask, bid)
    net_delta = (ask - bid) * delta * 100 if None not in (ask, bid, delta) else None
    nb, na = _num(row.get("nbbo_bid")), _num(row.get("nbbo_ask"))
    avg = _num(row.get("avg_price"))
    return {
        "tag": tag,
        "date": str(row.get("date"))[:10],
        "oi_start": oi_start,
        "oi_added": added,
        "pending": pending,
        "volume": volume,
        "ask": ask,
        "bid": bid,
        "mid": mid,
        "buyers": buyers,
        "writers": writers,
        "split_note": note,
        "delta": delta,
        "net_delta": net_delta,
        "nbbo_bid": nb,
        "nbbo_ask": na,
        "avg_price": avg,
        "underlying_close": _num(row.get("underlying_close")),
        "implied_volatility": _num(row.get("implied_volatility")),
    }


def pick_tickers(rows: List[Dict[str, Any]], top: int, min_new_oi: int):
    """Group market OI-change rows by underlying; return (picked, excluded)."""
    groups: Dict[str, Dict[str, Any]] = {}
    excluded: List[str] = []
    for row in rows:
        added = _num(row.get("oi_diff_plain"))
        sym = str(row.get("underlying_symbol") or "").upper()
        if not sym or added is None or added <= 0:
            continue
        if sym in EXCLUDED or (row.get("issue_type") and row.get("issue_type") not in ("Common Stock", "ADR")):
            if sym not in excluded:
                excluded.append(sym)
            continue
        g = groups.setdefault(sym, {"ticker": sym, "new_oi": 0.0, "premium": 0.0, "contracts": 0})
        g["new_oi"] += added
        g["premium"] += _num(row.get("prev_total_premium")) or 0.0
        g["contracts"] += 1
    ranked = [g for g in groups.values() if g["new_oi"] >= min_new_oi and g["contracts"] >= 2]
    ranked.sort(key=lambda g: g["premium"], reverse=True)
    return ranked[:top], excluded


def pick_strikes(rows: List[Dict[str, Any]], count: int) -> List[Dict[str, Any]]:
    """Contracts with the largest OI added (> 0)."""
    good = [r for r in rows if (_num(r.get("oi_diff_plain")) or 0) > 0 and parse_occ(r.get("option_symbol"))]
    good.sort(key=lambda r: _num(r.get("oi_diff_plain")) or 0, reverse=True)
    return good[:count]


# --------------------------------------------------------------------------- render

_STRIKE_HEADER = (
    "| Day | OI at start | OI added | Volume (ask / bid / mid) | Opened by buyers (est.) "
    "| Opened by writers (est.) | Delta | Net delta | Bid / Ask | Bid-ask cost | Filled cost |\n"
    "|---|---|---|---|---|---|---|---|---|---|---|"
)


def _cost_cells(r: Dict[str, Any]) -> List[str]:
    nb, na = r["nbbo_bid"], r["nbbo_ask"]
    if nb is None or na is None or na <= 0:
        bid_ask, spread = "n/a", "n/a"
    elif nb <= 0:
        bid_ask, spread = f"{nb:.2f} / {na:.2f}", "n/a (no bid)"
    elif nb > na:
        bid_ask, spread = f"{nb:.2f} / {na:.2f}", "n/a (crossed)"
    elif nb == na:
        bid_ask, spread = f"{nb:.2f} / {na:.2f}", "$0 (locked)"
    else:
        bid_ask = f"{nb:.2f} / {na:.2f}"
        mid = (nb + na) / 2
        cost = (na - nb) * 100
        pct = f" ({(na - nb) / mid * 100:.1f}%)" if mid > 0 else ""
        spread = f"${cost:,.0f}{pct}"
    avg, vol = r["avg_price"], r["volume"]
    if avg is None:
        filled = "n/a"
    else:
        total = _money(avg * vol * 100) if vol is not None else "n/a"
        filled = f"${avg * 100:,.0f} · {total}"
    return [bid_ask, spread, filled]


def render_strike_row(r: Dict[str, Any]) -> str:
    day = _day_label(r["date"]) + (" (pending)" if r["pending"] else "")
    added = "pending" if r["pending"] else _signed(r["oi_added"])
    vol = f"{_commas(r['volume'])} ({_commas(r['ask'])} / {_commas(r['bid'])} / {_commas(r['mid'])})"
    if r["buyers"] is not None:
        buyers = f"~{_round_to(r['buyers'], 10):,}"
        writers = f"~{_round_to(r['writers'], 10):,}"
    else:
        buyers = writers = r["split_note"] or "n/a"
    delta = "n/a" if r["delta"] is None else f"{r['delta']:.2f}"
    net = "n/a" if r["net_delta"] is None else _signed(_round_to(r["net_delta"], 100))
    cells = [day, _commas(r["oi_start"]), added, vol, buyers, writers, delta, net, *_cost_cells(r)]
    return "| " + " | ".join(cells) + " |"


def render_ticker(entry: Dict[str, Any], scan: Dict[str, Any]) -> str:
    """One ticker's markdown section: ticker days, then expiry > strike tables."""
    t = entry["ticker"]
    lines = [f"### {t}", "", "**Ticker days**", ""]
    lines.append(
        "| Day | Close | Call ask vol | Call bid vol | Put ask vol | Put bid vol "
        "| Net call premium | Net put premium | Net delta (shown strikes) |"
    )
    lines.append("|---|---|---|---|---|---|---|---|---|")
    days = [scan.get("d_minus_2"), scan.get("d_minus_1"), scan["d"]]
    vol_by_date = {str(r.get("date"))[:10]: r for r in entry.get("options_volume", [])}
    for day in [x for x in days if x]:
        v = vol_by_date.get(day, {})
        close = entry.get("closes", {}).get(day)
        net = entry.get("net_delta_by_day", {}).get(day)
        lines.append(
            "| " + " | ".join([
                _day_label(day),
                "n/a" if close is None else f"{close:,.2f}",
                _commas(_num(v.get("call_volume_ask_side"))),
                _commas(_num(v.get("call_volume_bid_side"))),
                _commas(_num(v.get("put_volume_ask_side"))),
                _commas(_num(v.get("put_volume_bid_side"))),
                _money(_num(v.get("net_call_premium"))),
                _money(_num(v.get("net_put_premium"))),
                "n/a" if net is None else _signed(_round_to(net, 100)),
            ]) + " |"
        )
    contracts = sorted(
        entry.get("contracts", []),
        key=lambda c: (c["expiry"], 0 if c["cp"] == "C" else 1, c["strike"]),
    )
    current_exp = None
    for c in contracts:
        if c["expiry"] != current_exp:
            current_exp = c["expiry"]
            lines += ["", f"#### Exp {current_exp}"]
        lines += ["", f"##### {c['label']}", ""]
        if not c["rows"]:
            lines.append("no contract history retrieved")
            continue
        lines.append(_STRIKE_HEADER)
        lines += [render_strike_row(r) for r in c["rows"]]
    return "\n".join(lines) + "\n"


def render_header(scan: Dict[str, Any]) -> str:
    first = (
        f"D = {_day_label(scan['d'])} · NEXT {_day_label(scan['next'])} · "
        "open interest fields for review, not recommendations"
    )
    if scan.get("forced"):
        first += " · forced rerun"
    lines = [first, "", "### Tickers", ""]
    for e in scan["tickers"]:
        price = e.get("stock_price")
        earnings = e.get("next_earnings_date")
        lines.append(
            f"- {e['ticker']} · close on D {'n/a' if price is None else f'${price:,.2f}'} · "
            f"new OI on D {_commas(e['new_oi'])} · premium {_money(e['premium'])} · "
            + (f"earnings {str(earnings)[:10]} · " if earnings else "")
            + f"{e.get('repeat', 'new')}"
        )
    if not scan["tickers"]:
        lines.append("no data retrieved")
    return "\n".join(lines) + "\n"


def render_footer(scan: Dict[str, Any]) -> str:
    lines = [
        "### Notes",
        "",
        "- Opened by buyers/writers are estimates: OI added split by ask vs bid volume that day.",
        "- Delta is Black-Scholes from UW's implied volatility and that day's close (UW's history has no delta column); on expiry day it is 0 or 1 by moneyness.",
        "- Net delta = (ask vol - bid vol) x delta x 100, in shares; it assumes ask = bought, bid = sold.",
        "- Bid / Ask is the end-of-day quote; bid-ask cost shows n/a when the quote is crossed or has no bid.",
        "- Filled cost = average fill per contract and total traded that day (all volume, not only new contracts).",
        "- NEXT rows: that session's OI change is published after it, so it is pending.",
    ]
    for note in scan.get("mid_notes", []):
        lines.append(f"- {note}")
    lines += ["", "### Data gaps", ""]
    gaps = scan.get("gaps", [])
    lines += [f"- {g}" for g in gaps] if gaps else ["none"]
    lines += ["", "## Verdict", ""]
    for e in scan["tickers"]:
        lines.append(f"- {e['ticker']}: WATCH - new OI {_commas(e['new_oi'])} on {scan['d']}")
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------- fetch


def _api_key() -> str:
    from src.config.accessor import get_env_value

    return get_env_value("UW_API_KEY", "").strip()


def default_fetch(path: str, params: Dict[str, Any]) -> Any:
    """Throttled UW REST GET returning the decoded JSON body."""
    import requests

    from backtest.loaders._http import resolve_min_interval, throttled_get

    key = _api_key()
    if not key:
        raise UwReportError("UW_API_KEY is not set")
    response = None
    for attempt in range(RETRIES + 1):
        try:
            response = throttled_get(
                BASE_URL + path,
                host_key=HOST_KEY,
                min_interval=resolve_min_interval(MIN_INTERVAL_ENV, DEFAULT_MIN_INTERVAL_S),
                params={k: str(v) for k, v in params.items()},
                headers={"Authorization": f"Bearer {key}", "Accept": "application/json"},
                timeout=30.0,
            )
        except requests.RequestException as exc:
            if attempt == RETRIES:
                raise UwReportError(f"{path}: {exc}") from exc
            time.sleep(2.0 * (attempt + 1))
            continue
        if response.status_code == 429 or response.status_code >= 500:
            if attempt < RETRIES:
                time.sleep(5.0 * (attempt + 1))
                continue
        break
    if response is None or response.status_code >= 400:
        code = getattr(response, "status_code", "?")
        text = getattr(response, "text", "")[:200]
        raise UwReportError(f"{path}: HTTP {code} {text}")
    return response.json()


def _rows(payload: Any, key: str = "data") -> List[Dict[str, Any]]:
    data = payload.get(key) if isinstance(payload, dict) else payload
    return [r for r in data if isinstance(r, dict)] if isinstance(data, list) else []


def out_dir() -> Path:
    return Path(os.getenv(OUT_DIR_ENV, "").strip() or DEFAULT_OUT_DIR).expanduser()


def run_scan(
    *,
    top_tickers: int = 5,
    strikes_per_ticker: int = 5,
    min_new_oi: int = 1000,
    force: bool = False,
    tickers: Optional[List[str]] = None,
    fetch: Fetch = default_fetch,
    directory: Optional[Path] = None,
) -> Dict[str, Any]:
    """Fetch and save one scan; returns the scan dict (also written to disk)."""
    folder = directory or out_dir()
    folder.mkdir(parents=True, exist_ok=True)
    gaps: List[str] = []

    market = _rows(fetch("/api/market/oi-change", {"limit": 200, "order": "desc"}))
    if not market:
        raise UwReportError("market-wide OI change returned no rows")
    d = str(market[0].get("last_date"))[:10]
    next_day = str(market[0].get("curr_date"))[:10]

    history_path = folder / "history.json"
    history: Optional[Dict[str, Any]] = None
    if history_path.is_file():
        try:
            history = json.loads(history_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            history = None
    same_session = bool(history and str(history.get("next", ""))[:10] == next_day)
    if same_session and not force:
        return {"already_done": True, "d": d, "next": next_day}

    if tickers:
        picked = [{"ticker": t.strip().upper().replace(".US", ""), "new_oi": 0.0, "premium": 0.0, "contracts": 0}
                  for t in tickers if t.strip()]
        excluded: List[str] = []
    else:
        picked, excluded = pick_tickers(market, top_tickers, min_new_oi)

    entries: List[Dict[str, Any]] = []
    all_dates: Dict[str, None] = {}
    mid_notes: List[str] = []
    for g in picked:
        t = g["ticker"]
        entry: Dict[str, Any] = dict(g)
        try:
            t_rows = _rows(fetch(f"/api/stock/{t}/oi-change", {"limit": 200, "order": "desc"}))
        except UwReportError as exc:
            gaps.append(f"{t}: OI change call failed ({exc}); strikes picked from the market-wide rows")
            t_rows = [r for r in market if str(r.get("underlying_symbol", "")).upper() == t]
        if tickers:
            entry["new_oi"] = sum((_num(r.get("oi_diff_plain")) or 0) for r in t_rows if (_num(r.get("oi_diff_plain")) or 0) > 0)
            entry["premium"] = sum((_num(r.get("prev_total_premium")) or 0) for r in t_rows if (_num(r.get("oi_diff_plain")) or 0) > 0)
        first = t_rows[0] if t_rows else {}
        entry["stock_price"] = _num(first.get("stock_price"))
        entry["next_earnings_date"] = first.get("next_earnings_date")
        try:
            entry["options_volume"] = _rows(fetch(f"/api/stock/{t}/options-volume", {"limit": 6}))
        except UwReportError as exc:
            gaps.append(f"{t}: options volume call failed ({exc})")
            entry["options_volume"] = []
        contracts = []
        for r in pick_strikes(t_rows, strikes_per_ticker):
            occ = parse_occ(r["option_symbol"])
            try:
                hist = _rows(fetch(f"/api/option-contract/{r['option_symbol']}/historic", {"limit": 8}), "chains")
            except UwReportError as exc:
                gaps.append(f"{t} {occ['label']} exp {occ['expiry']}: contract history failed ({exc})")
                hist = []
            for h in hist:
                if h.get("date"):
                    all_dates[str(h["date"])[:10]] = None
            rows = day_rows(hist, d, next_day, occ)
            if hist and not rows:
                gaps.append(f"{t} {occ['label']} exp {occ['expiry']}: history has no row for D")
            for dr in rows:
                sided = (dr["ask"] or 0) + (dr["bid"] or 0)
                label = f"{t} {occ['label']} exp {occ['expiry']} on {_day_label(dr['date'])}"
                if not dr["pending"] and dr["buyers"] is not None and dr["volume"] and sided / dr["volume"] < 0.5:
                    mid_notes.append(
                        f"{label}: only {sided / dr['volume']:.0%} of volume has a side, buyer/writer split unreliable"
                    )
                elif not dr["pending"] and dr["volume"] and dr["mid"] and dr["mid"] / dr["volume"] > 0.3:
                    mid_notes.append(
                        f"{t} {occ['label']} exp {occ['expiry']} on {_day_label(dr['date'])}: "
                        "large mid volume, side split unreliable"
                    )
            contracts.append({**occ, "option_symbol": r["option_symbol"], "rows": rows})
        entry["contracts"] = contracts
        closes: Dict[str, float] = {}
        net_by_day: Dict[str, float] = {}
        for c in contracts:
            for dr in c["rows"]:
                if dr["underlying_close"] is not None:
                    closes.setdefault(dr["date"], dr["underlying_close"])
                if dr["net_delta"] is not None and not dr["pending"]:
                    net_by_day[dr["date"]] = net_by_day.get(dr["date"], 0.0) + dr["net_delta"]
        entry["closes"] = closes
        if closes.get(d) is not None:
            entry["stock_price"] = closes[d]
        entry["net_delta_by_day"] = net_by_day
        entries.append(entry)

    sorted_dates = sorted(x for x in all_dates if x <= d)
    d_minus_1 = sorted_dates[-2] if len(sorted_dates) >= 2 else None
    d_minus_2 = sorted_dates[-3] if len(sorted_dates) >= 3 else None

    prior = {str(x.get("ticker")): int(x.get("days") or 1) for x in (history or {}).get("tickers", []) if isinstance(x, dict)}
    for e in entries:
        if history is None:
            e["repeat"], e["days"] = "first run", 1
        elif e["ticker"] in prior:
            days = prior[e["ticker"]] if same_session else prior[e["ticker"]] + 1
            e["days"] = days
            e["repeat"] = "new" if days == 1 else f"day {days} in a row"
        else:
            e["repeat"], e["days"] = "new", 1

    for sym in excluded:
        if sym not in EXCLUDED:
            gaps.append(f"{sym}: excluded as ETF or index")

    scan = {
        "d": d,
        "next": next_day,
        "d_minus_1": d_minus_1,
        "d_minus_2": d_minus_2,
        "forced": same_session,
        "tickers": entries,
        "gaps": gaps,
        "mid_notes": mid_notes,
    }
    (folder / "scan.json").write_text(json.dumps(scan, indent=1, default=str), encoding="utf-8")
    history_path.write_text(
        json.dumps({
            "next": next_day,
            "d": d,
            "tickers": [{"ticker": e["ticker"], "new_oi": int(e["new_oi"]), "days": e["days"]} for e in entries],
        }, indent=1),
        encoding="utf-8",
    )
    return scan


def load_scan(directory: Optional[Path] = None) -> Dict[str, Any]:
    path = (directory or out_dir()) / "scan.json"
    if not path.is_file():
        raise UwReportError("no saved scan: call uw_oi_report with action \"scan\" first")
    return json.loads(path.read_text(encoding="utf-8"))


# --------------------------------------------------------------------------- tool

DESCRIPTION = (
    "Unusual Whales new open interest review (US options). action \"scan\": finds the "
    "tickers with the most new OI market-wide (ETFs/indices dropped), fetches per-strike "
    "history (D-2, D-1, D, NEXT) and saves it; returns the report header, the ticker list "
    "and the footer (notes, data gaps, verdict). action \"ticker\": returns one ticker's "
    "finished markdown section (expiry > strike > history table with OI, buyers/writers "
    "est., delta, net delta, bid/ask, bid-ask cost, filled cost) from the saved scan. "
    "Fields only, no bullish/bearish labels. Paste returned markdown unchanged."
)


class UwOiReportTool(BaseTool):
    """Daily new-OI review report built in code from UW REST data."""

    name = "uw_oi_report"
    description = DESCRIPTION
    parameters = {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": ["scan", "ticker"]},
            "ticker": {"type": "string", "description": "For action \"ticker\": one ticker from the scan's list."},
            "top_tickers": {"type": "integer", "minimum": 1, "maximum": 10, "description": "Scan: tickers to pick (default 5)."},
            "strikes_per_ticker": {"type": "integer", "minimum": 1, "maximum": 10, "description": "Scan: strikes per ticker (default 5)."},
            "min_new_oi": {"type": "integer", "minimum": 0, "description": "Scan: minimum new OI per ticker (default 1000)."},
            "force": {"type": "boolean", "description": "Scan: rerun even if this session was already scanned (default false)."},
            "tickers": {"type": "array", "items": {"type": "string"}, "description": "Scan: use these tickers instead of the market-wide pick."},
        },
        "required": ["action"],
    }
    repeatable = True
    is_readonly = False

    def execute(self, **kwargs: Any) -> str:
        action = kwargs.get("action")
        try:
            if action == "scan":
                scan = run_scan(
                    top_tickers=int(kwargs.get("top_tickers") or 5),
                    strikes_per_ticker=int(kwargs.get("strikes_per_ticker") or 5),
                    min_new_oi=int(kwargs.get("min_new_oi") if kwargs.get("min_new_oi") is not None else 1000),
                    force=bool(kwargs.get("force")),
                    tickers=kwargs.get("tickers") or None,
                )
                if scan.get("already_done"):
                    return json.dumps({
                        "status": "already_done",
                        "message": f"Session D={scan['d']} (NEXT {scan['next']}) was already scanned. "
                                   "Say so in one line and stop, unless the run asked to force a rerun.",
                    })
                return json.dumps({
                    "status": "ok",
                    "tickers": [e["ticker"] for e in scan["tickers"]],
                    "header_markdown": render_header(scan),
                    "footer_markdown": render_footer(scan),
                }, ensure_ascii=False)
            if action == "ticker":
                scan = load_scan()
                want = str(kwargs.get("ticker") or "").strip().upper().replace(".US", "")
                for entry in scan["tickers"]:
                    if entry["ticker"] == want:
                        return json.dumps({"status": "ok", "ticker": want,
                                           "markdown": render_ticker(entry, scan)}, ensure_ascii=False)
                return json.dumps({"status": "error", "error": f"{want} is not in the saved scan",
                                   "tickers": [e["ticker"] for e in scan["tickers"]]})
            return json.dumps({"status": "error", "error": "action must be \"scan\" or \"ticker\""})
        except UwReportError as exc:
            return json.dumps({"status": "error", "error": str(exc)})
        except Exception as exc:  # noqa: BLE001 - report, never crash the agent loop
            return json.dumps({"status": "error", "error": f"{type(exc).__name__}: {exc}"})
