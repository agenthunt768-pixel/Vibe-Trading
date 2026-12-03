"""Unusual Whales end-of-day option chains in Optopsy's column layout.

[Unusual Whales fork] UW serves a full chain for a past session from

  GET /api/stock/{ticker}/option-contracts?date=YYYY-MM-DD&limit=500&page=N  (N from 0)

Each row is one contract at that day's close: NBBO bid/ask, delta and the other
greeks, implied volatility, volume and open interest. Rows come sorted by
volume, 500 per page (GLD runs to about 14 pages a day). How far back ``date``
reaches depends on the UW plan; an earlier date answers HTTP 403
``historic_data_access_missing``.

Each finished session is cached as gzip CSV under
``~/.vibe-trading/cache/uw_option_chains/<TICKER>/<date>.<version>.csv.gz`` so reruns
and parameter sweeps cost no further calls. Today's session is never cached
because it is still changing.
"""

from __future__ import annotations

import logging
import os
import re
from datetime import date as _date
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional

import pandas as pd

logger = logging.getLogger(__name__)

API_KEY_ENV = "UW_API_KEY"
CHAIN_URL = "https://api.unusualwhales.com/api/stock/{ticker}/option-contracts"
PAGE_SIZE = 500
# GLD needs ~14 pages; SPY-sized chains need more. A hard stop guards
# against a server that keeps answering full pages.
MAX_PAGES = 80
HOST_KEY = "unusualwhales"
MIN_INTERVAL_ENV = "VIBE_TRADING_UNUSUALWHALES_MIN_INTERVAL"
# UW's default plan allows 120 requests per minute.
DEFAULT_MIN_INTERVAL_S = 0.5
# Extra tries for a page that hits 429, a 5xx or a dropped connection.
RETRIES = 3
CACHE_DIR_ENV = "VIBE_TRADING_UW_CHAIN_CACHE"
# Bumped when cached rows change meaning; older files are ignored.
# v2: first build skipped page 0 (UW pages are 0-based).
CACHE_VERSION = "v2"

#: Columns Optopsy requires, then the optional ones it uses when present.
REQUIRED_COLUMNS = [
    "underlying_symbol",
    "option_type",
    "expiration",
    "quote_date",
    "strike",
    "bid",
    "ask",
    "delta",
]
OPTIONAL_COLUMNS = [
    "underlying_price",
    "gamma",
    "theta",
    "vega",
    "implied_volatility",
    "volume",
    "open_interest",
]
CHAIN_COLUMNS = REQUIRED_COLUMNS + OPTIONAL_COLUMNS

# OCC symbol: root, YYMMDD, C/P, strike x 1000 (8 digits).
_OCC_RE = re.compile(r"^(?P<root>[A-Z0-9.]+?)(?P<ymd>\d{6})(?P<cp>[CP])(?P<strike>\d{8})$")

_NUMERIC_FIELDS = {
    "bid": "nbbo_bid",
    "ask": "nbbo_ask",
    "delta": "delta",
    "gamma": "gamma",
    "theta": "theta",
    "vega": "vega",
    "implied_volatility": "implied_volatility",
    "volume": "volume",
    "open_interest": "open_interest",
}


class ChainAccessError(RuntimeError):
    """UW refused a dated chain (plan history limit, bad key, bad ticker)."""


def api_key() -> str:
    """Return the configured UW API key, or an empty string."""
    from src.config.accessor import get_env_value

    return get_env_value(API_KEY_ENV, "").strip()


def cache_root() -> Path:
    """Directory holding cached chains, one sub-folder per ticker."""
    override = os.getenv(CACHE_DIR_ENV, "").strip()
    if override:
        return Path(override).expanduser()
    return Path.home() / ".vibe-trading" / "cache" / "uw_option_chains"


def to_uw_ticker(code: str) -> str:
    """``GLD.US`` -> ``GLD``; a bare ticker passes through upper-cased."""
    upper = code.strip().upper()
    return upper[: -len(".US")] if upper.endswith(".US") else upper


def parse_occ(symbol: str) -> Optional[Dict[str, Any]]:
    """Split an OCC option symbol into root, expiration, type and strike.

    Args:
        symbol: Such as ``GLD261218C00330000``.

    Returns:
        ``{"root", "expiration", "option_type", "strike"}`` with
        ``option_type`` ``"c"``/``"p"``, or ``None`` when it does not parse.
    """
    match = _OCC_RE.match(str(symbol or "").strip().upper())
    if not match:
        return None
    ymd = match.group("ymd")
    return {
        "root": match.group("root"),
        "expiration": pd.Timestamp(f"20{ymd[:2]}-{ymd[2:4]}-{ymd[4:]}"),
        "option_type": match.group("cp").lower(),
        "strike": int(match.group("strike")) / 1000.0,
    }


def rows_to_frame(rows: Iterable[Dict[str, Any]], ticker: str, quote_date: str) -> pd.DataFrame:
    """Map UW contract rows for one session onto Optopsy's columns.

    Rows whose symbol does not parse, or that lack a bid, ask or delta, are
    dropped: Optopsy cannot price or select them.

    Args:
        rows: UW ``option-contracts`` rows.
        ticker: Underlying, such as ``GLD``.
        quote_date: Session date ``YYYY-MM-DD``.

    Returns:
        Frame with :data:`CHAIN_COLUMNS` (``underlying_price`` left empty;
        the runner fills it from daily closes).
    """
    records: List[Dict[str, Any]] = []
    for row in rows:
        parsed = parse_occ(row.get("option_symbol", ""))
        if parsed is None:
            continue
        record: Dict[str, Any] = {
            "underlying_symbol": ticker,
            "option_type": parsed["option_type"],
            "expiration": parsed["expiration"],
            "quote_date": pd.Timestamp(quote_date),
            "strike": parsed["strike"],
            "underlying_price": float("nan"),
        }
        for column, field in _NUMERIC_FIELDS.items():
            record[column] = row.get(field)
        records.append(record)
    if not records:
        return pd.DataFrame(columns=CHAIN_COLUMNS)
    frame = pd.DataFrame.from_records(records)
    for column in _NUMERIC_FIELDS:
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    frame = frame.dropna(subset=["bid", "ask", "delta"])
    frame = frame.drop_duplicates(subset=["option_type", "expiration", "strike"], keep="first")
    return frame[CHAIN_COLUMNS].reset_index(drop=True)


def _min_interval() -> float:
    from backtest.loaders._http import resolve_min_interval

    return resolve_min_interval(MIN_INTERVAL_ENV, DEFAULT_MIN_INTERVAL_S)


def _get_page(ticker: str, quote_date: str, page: int, key: str) -> List[Dict[str, Any]]:
    """One throttled page of the dated chain."""
    import time

    import requests

    from backtest.loaders._http import throttled_get

    response = None
    for attempt in range(RETRIES + 1):
        try:
            response = throttled_get(
                CHAIN_URL.format(ticker=ticker),
                host_key=HOST_KEY,
                min_interval=_min_interval(),
                params={"date": quote_date, "limit": str(PAGE_SIZE), "page": str(page)},
                headers={"Authorization": f"Bearer {key}", "Accept": "application/json"},
                timeout=30.0,
            )
        except requests.RequestException as exc:
            if attempt == RETRIES:
                raise ChainAccessError(f"UW chain {ticker} {quote_date}: {exc}") from exc
            time.sleep(2.0 * (attempt + 1))
            continue
        if response.status_code == 429 or response.status_code >= 500:
            if attempt < RETRIES:
                time.sleep(5.0 * (attempt + 1))
                continue
        break
    if response.status_code in (401, 403, 404, 422):
        try:
            detail = response.json().get("message") or response.text
        except (ValueError, AttributeError):
            detail = response.text
        raise ChainAccessError(f"UW chain {ticker} {quote_date}: HTTP {response.status_code}: {str(detail)[:300]}")
    try:
        response.raise_for_status()
    except requests.HTTPError as exc:
        raise ChainAccessError(f"UW chain {ticker} {quote_date}: {exc}") from exc
    payload = response.json()
    data = payload.get("data") if isinstance(payload, dict) else None
    return [row for row in data if isinstance(row, dict)] if isinstance(data, list) else []


def fetch_day_rows(ticker: str, quote_date: str, key: str) -> List[Dict[str, Any]]:
    """All pages of one session's chain."""
    rows: List[Dict[str, Any]] = []
    # UW pages are 0-based: page=0 holds the 500 highest-volume contracts.
    for page in range(MAX_PAGES):
        batch = _get_page(ticker, quote_date, page, key)
        rows.extend(batch)
        if len(batch) < PAGE_SIZE:
            break
    else:
        logger.warning("UW chain %s %s stopped at %d pages", ticker, quote_date, MAX_PAGES)
    return rows


def _cache_path(ticker: str, quote_date: str) -> Path:
    return cache_root() / ticker / f"{quote_date}.{CACHE_VERSION}.csv.gz"


def _read_cache(path: Path) -> Optional[pd.DataFrame]:
    if not path.is_file():
        return None
    try:
        frame = pd.read_csv(path, parse_dates=["expiration", "quote_date"])
    except (OSError, ValueError) as exc:
        logger.warning("ignoring unreadable chain cache %s: %s", path, exc)
        return None
    missing = [c for c in CHAIN_COLUMNS if c not in frame.columns]
    return None if missing else frame[CHAIN_COLUMNS]


def _write_cache(path: Path, frame: pd.DataFrame) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        frame.to_csv(tmp, index=False, compression="gzip")
        tmp.replace(path)
    except OSError as exc:
        logger.warning("could not cache chain %s: %s", path, exc)


def load_day(
    ticker: str,
    quote_date: str,
    *,
    key: Optional[str] = None,
    use_cache: bool = True,
    fetch_rows: Optional[Callable[[str, str, str], List[Dict[str, Any]]]] = None,
) -> pd.DataFrame:
    """One session's chain, from cache when possible.

    Args:
        ticker: Underlying, ``GLD`` or ``GLD.US``.
        quote_date: Session date ``YYYY-MM-DD``.
        key: UW API key; read from ``UW_API_KEY`` when omitted.
        use_cache: Read and write the on-disk cache.
        fetch_rows: Row fetcher override (tests).

    Returns:
        Chain frame in :data:`CHAIN_COLUMNS` (empty when UW has no rows,
        for example on a market holiday).

    Raises:
        ChainAccessError: When UW refuses the request.
    """
    ticker = to_uw_ticker(ticker)
    path = _cache_path(ticker, quote_date)
    if use_cache:
        cached = _read_cache(path)
        if cached is not None:
            return cached
    key = key if key is not None else api_key()
    if not key and fetch_rows is None:
        raise ChainAccessError(f"{API_KEY_ENV} is not set")
    rows = (fetch_rows or fetch_day_rows)(ticker, quote_date, key)
    frame = rows_to_frame(rows, ticker, quote_date)
    if use_cache and not frame.empty and pd.Timestamp(quote_date).date() < _date.today():
        _write_cache(path, frame)
    return frame


def load_chain(
    ticker: str,
    sessions: Iterable[str],
    *,
    max_dte: Optional[int] = None,
    key: Optional[str] = None,
    use_cache: bool = True,
    progress: Optional[Callable[[int, int, str], None]] = None,
    fetch_rows: Optional[Callable[[str, str, str], List[Dict[str, Any]]]] = None,
) -> pd.DataFrame:
    """Stack the chains of several sessions.

    Args:
        ticker: Underlying, ``GLD`` or ``GLD.US``.
        sessions: Session dates ``YYYY-MM-DD`` (trading days).
        max_dte: Keep contracts expiring within this many calendar days of
            each quote date (``None`` keeps all). Optopsy never needs a
            contract further out than the strategy's ``max_entry_dte``.
        key: UW API key; read from ``UW_API_KEY`` when omitted.
        use_cache: Read and write the on-disk cache.
        progress: Called as ``progress(done, total, date)`` after each day.
        fetch_rows: Row fetcher override (tests).

    Returns:
        One frame for all sessions, sorted by quote date.
    """
    days = list(sessions)
    frames: List[pd.DataFrame] = []
    for index, quote_date in enumerate(days, start=1):
        frame = load_day(ticker, quote_date, key=key, use_cache=use_cache, fetch_rows=fetch_rows)
        if max_dte is not None and not frame.empty:
            dte = (frame["expiration"] - frame["quote_date"]).dt.days
            frame = frame[(dte >= 0) & (dte <= max_dte)]
        if not frame.empty:
            frames.append(frame)
        if progress is not None:
            progress(index, len(days), quote_date)
    if not frames:
        return pd.DataFrame(columns=CHAIN_COLUMNS)
    chain = pd.concat(frames, ignore_index=True)
    return chain.sort_values(["quote_date", "expiration", "strike", "option_type"], kind="mergesort").reset_index(
        drop=True
    )
