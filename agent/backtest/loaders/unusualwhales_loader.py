"""Unusual Whales loader: key-gated US stock/ETF OHLCV from the UW REST API.

Unusual Whales (https://api.unusualwhales.com) serves candles from one endpoint,
authenticated with ``Authorization: Bearer <UW_API_KEY>``:

  GET /api/stock/{ticker}/ohlc/{candle_size}

* Daily (``1d``): returns about one year of bars ending at ``end_date``, newest
  first. Recent years carry one row per session (``market_time``
  ``pr``/``r``/``po``); only regular-session rows (``r``) are kept. Older history
  (back to about 2010) is paged by moving ``end_date`` back a year at a time.
* Intraday (``1m``/``5m``/``15m``/``30m``/``1h``/``4h``): one trading day per call
  via ``date=YYYY-MM-DD``; regular-session bars only.

If UW can't cover the requested start, the symbol is left out instead of being
served partially, so the fallback chain hands the whole window to the next
source (Yahoo) and a backtest never mixes sources inside one series.

Price caliber "split": daily bars are split-adjusted backward (checked on the
NVDA 10:1 split of 2024-06-10: no jump, pre-split volume scaled x10). Older
years also look dividend-adjusted while recent ones match traded prices, so the
series is not labeled ``split_dividend``.

Symbol convention: ``AAPL.US`` -> ``AAPL``; a bare ``AAPL`` passes through.
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

import pandas as pd

from backtest.loaders._http import resolve_min_interval, throttled_get_json
from backtest.loaders.base import cached_loader_fetch, validate_date_range
from backtest.loaders.registry import register

logger = logging.getLogger(__name__)

_API_KEY_ENV = "UW_API_KEY"
_BASE_URL = "https://api.unusualwhales.com/api/stock/{ticker}/ohlc/{candle}"

_HOST_KEY = "unusualwhales"
_MIN_INTERVAL_ENV = "VIBE_TRADING_UNUSUALWHALES_MIN_INTERVAL"
# UW's default plan limit is 120 requests per minute.
_DEFAULT_MIN_INTERVAL_S = 0.5

_OHLCV_COLUMNS = ["open", "high", "low", "close", "volume"]
_REGULAR_SESSION = "r"

# A requested start this many days before UW's first bar still counts as
# covered (weekends, holidays, a start date on a non-trading day).
_COVERAGE_SLACK_DAYS = 7
# Upper bound on yearly pages for one daily request.
_MAX_DAILY_PAGES = 30
# Upper bound on trading days fetched one call each for intraday windows.
_MAX_INTRADAY_DAYS = 120

_DAILY_ALIASES = {"1d", "d", "day", "daily"}
_INTRADAY_MAP = {
    "1m": "1m",
    "1min": "1m",
    "5m": "5m",
    "5min": "5m",
    "15m": "15m",
    "15min": "15m",
    "30m": "30m",
    "30min": "30m",
    "1h": "1h",
    "60m": "1h",
    "60min": "1h",
    "4h": "4h",
}


def _api_key() -> str:
    """Return the configured UW API key, or an empty string."""
    from src.config.accessor import get_env_value

    return get_env_value(_API_KEY_ENV, "").strip()


def _min_interval() -> float:
    """Resolve the per-call minimum spacing, honoring the env override."""
    return resolve_min_interval(_MIN_INTERVAL_ENV, _DEFAULT_MIN_INTERVAL_S)


def _to_uw_symbol(code: str) -> str:
    """Translate a project symbol into UW's ticker convention."""
    upper = code.strip().upper()
    if upper.endswith(".US"):
        return upper[: -len(".US")]
    return upper


def _is_supported(code: str) -> bool:
    """UW covers US listings only: ``.US`` symbols or bare tickers."""
    upper = code.strip().upper()
    return upper.endswith(".US") or (bool(upper) and "." not in upper and "=" not in upper and not upper.startswith("^"))


def _candle_size(interval: str) -> Optional[str]:
    """Map a project interval to a UW candle size, or ``None`` if unsupported.

    Case matters for one suffix: ``1M`` is a month (unsupported), ``1m`` a minute.
    """
    raw = str(interval or "1D").strip()
    if raw.lower() in _DAILY_ALIASES:
        return "1d"
    if raw.endswith("M") and not raw.lower().endswith("min"):
        return None
    return _INTRADAY_MAP.get(raw.lower())


def _rows(payload: Any) -> List[Dict[str, Any]]:
    """Return the row list from a UW ``{"data": [...]}`` body."""
    if isinstance(payload, dict):
        data = payload.get("data")
        if isinstance(data, list):
            return [row for row in data if isinstance(row, dict)]
    return []


def _regular(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Keep regular-session rows; rows without a session tag are kept."""
    return [row for row in rows if row.get("market_time", _REGULAR_SESSION) == _REGULAR_SESSION]


def _frame(rows: List[Dict[str, Any]], *, time_key: str, intraday: bool) -> pd.DataFrame:
    """Normalize UW rows into the project's OHLCV frame."""
    if not rows:
        return pd.DataFrame()
    raw = pd.DataFrame(rows)
    if time_key not in raw.columns:
        return pd.DataFrame()
    stamps = raw[time_key]
    if pd.api.types.is_numeric_dtype(stamps):
        index = pd.to_datetime(stamps, unit="s", utc=True)
    else:
        index = pd.to_datetime(stamps, utc=True, errors="coerce")
    index = index.dt.tz_convert(None)
    if not intraday:
        index = index.dt.normalize()

    frame = pd.DataFrame(index=pd.DatetimeIndex(index, name="trade_date"))
    for column in _OHLCV_COLUMNS:
        values = raw[column] if column in raw.columns else None
        frame[column] = pd.to_numeric(values, errors="coerce").to_numpy() if values is not None else float("nan")
    frame["volume"] = frame["volume"].fillna(0.0)
    frame = frame[frame.index.notna()]
    frame = frame.dropna(subset=["open", "high", "low", "close"])
    frame = frame[~frame.index.duplicated(keep="last")].astype(float).sort_index()
    frame = frame.astype("float64")
    frame.index = frame.index.astype("datetime64[ns]")
    frame.attrs.update(timezone="UTC", timestamp_basis="bar_open" if intraday else "session_date")
    return frame


def _clip(frame: pd.DataFrame, start_date: str, end_date: str) -> pd.DataFrame:
    """Keep bars inside ``[start_date, end_date]`` (dates inclusive)."""
    if frame.empty:
        return frame
    lower = pd.Timestamp(start_date).normalize()
    upper = pd.Timestamp(end_date).normalize() + pd.Timedelta(days=1)
    return frame[(frame.index >= lower) & (frame.index < upper)]


def _covers_start(frame: pd.DataFrame, start_date: str) -> bool:
    """Whether the first bar is close enough to the requested start."""
    if frame.empty:
        return False
    first = frame.index.min().normalize()
    return first <= pd.Timestamp(start_date).normalize() + pd.Timedelta(days=_COVERAGE_SLACK_DAYS)


@register
class DataLoader:
    """Unusual Whales US stock/ETF OHLCV loader (key-gated REST)."""

    name = "unusualwhales"
    markets = {"us_equity"}
    requires_auth = True

    def __init__(self) -> None:
        """Initialize without touching the network or credentials."""

    def is_available(self) -> bool:
        """Return whether ``UW_API_KEY`` is configured."""
        return bool(_api_key())

    def fetch(
        self,
        codes: List[str],
        start_date: str,
        end_date: str,
        *,
        interval: str = "1D",
        fields: Optional[List[str]] = None,
    ) -> Dict[str, pd.DataFrame]:
        """Fetch OHLCV keyed by the original project symbols.

        Symbols UW can't serve for the whole window (unsupported market, plan
        history limit, no data) are omitted so the fallback chain retries them.

        Args:
            codes: Project symbols such as ``AAPL.US``.
            start_date: Inclusive start date in ``YYYY-MM-DD`` format.
            end_date: Inclusive end date in ``YYYY-MM-DD`` format.
            interval: ``1D`` or an intraday size (``1m``/``5m``/``15m``/``30m``/``1H``/``4H``).
            fields: Ignored; included for interface compatibility.

        Returns:
            Mapping of symbol to a ``trade_date``-indexed float OHLCV frame.

        Raises:
            ValueError: If ``start_date`` > ``end_date``.
        """
        del fields
        validate_date_range(start_date, end_date)

        candle = _candle_size(interval)
        if candle is None:
            logger.warning("unusualwhales does not support interval=%r", interval)
            return {}
        api_key = _api_key()
        if not api_key:
            logger.warning("unusualwhales fetch skipped: %s not set", _API_KEY_ENV)
            return {}

        result: Dict[str, pd.DataFrame] = {}
        for code in codes:
            if not _is_supported(code):
                continue
            try:
                df = cached_loader_fetch(
                    source=self.name,
                    symbol=code,
                    timeframe=interval,
                    start_date=start_date,
                    end_date=end_date,
                    fields=None,
                    fetch=lambda code=code: self._fetch_one(code, start_date, end_date, candle, api_key),
                )
                if df is not None and not df.empty:
                    result[code] = df
            except Exception as exc:  # noqa: BLE001 - one symbol must not abort the batch
                logger.warning("unusualwhales failed for %s: %s", code, exc)
        return result

    def _get(self, ticker: str, candle: str, params: Dict[str, str], api_key: str) -> List[Dict[str, Any]]:
        """One throttled GET; returns the row list (empty on no data)."""
        payload = throttled_get_json(
            _BASE_URL.format(ticker=ticker, candle=candle),
            host_key=_HOST_KEY,
            min_interval=_min_interval(),
            params=params,
            headers={"Authorization": f"Bearer {api_key}", "Accept": "application/json"},
        )
        return _rows(payload)

    def _fetch_one(
        self, code: str, start_date: str, end_date: str, candle: str, api_key: str
    ) -> Optional[pd.DataFrame]:
        """Fetch one symbol's bars for the whole window, or ``None``."""
        ticker = _to_uw_symbol(code)
        if candle == "1d":
            frame = self._fetch_daily(ticker, start_date, end_date, api_key)
        else:
            frame = self._fetch_intraday(ticker, start_date, end_date, candle, api_key)
        frame = _clip(frame, start_date, end_date)
        if not _covers_start(frame, start_date):
            logger.info(
                "unusualwhales: %s history starts %s, after requested %s; leaving it to the next source",
                code,
                None if frame.empty else frame.index.min().date(),
                start_date,
            )
            return None
        return frame

    def _fetch_daily(self, ticker: str, start_date: str, end_date: str, api_key: str) -> pd.DataFrame:
        """Page yearly windows back from ``end_date`` until ``start_date`` is covered."""
        start = pd.Timestamp(start_date).normalize()
        cursor = pd.Timestamp(end_date).normalize()
        collected: List[Dict[str, Any]] = []
        for _ in range(_MAX_DAILY_PAGES):
            try:
                rows = _regular(self._get(ticker, "1d", {"end_date": cursor.strftime("%Y-%m-%d")}, api_key))
            except Exception as exc:  # noqa: BLE001 - plan history limit or transient error ends paging
                logger.info("unusualwhales daily paging for %s stopped at %s: %s", ticker, cursor.date(), exc)
                break
            if not rows:
                break
            collected.extend(rows)
            earliest = min(pd.Timestamp(row["date"]) for row in rows if row.get("date"))
            if earliest <= start:
                break
            next_cursor = earliest - pd.Timedelta(days=1)
            if next_cursor >= cursor:
                break
            cursor = next_cursor
        return _frame(collected, time_key="date", intraday=False)

    def _fetch_intraday(
        self, ticker: str, start_date: str, end_date: str, candle: str, api_key: str
    ) -> pd.DataFrame:
        """Fetch one call per weekday in the window (bounded)."""
        days = pd.bdate_range(start_date, end_date)
        if len(days) > _MAX_INTRADAY_DAYS:
            logger.warning(
                "unusualwhales intraday window for %s has %d days; limit is %d",
                ticker,
                len(days),
                _MAX_INTRADAY_DAYS,
            )
            return pd.DataFrame()
        collected: List[Dict[str, Any]] = []
        for day in days:
            try:
                collected.extend(
                    _regular(self._get(ticker, candle, {"date": day.strftime("%Y-%m-%d")}, api_key))
                )
            except Exception as exc:  # noqa: BLE001 - a holiday or plan limit must not abort the window
                logger.info("unusualwhales %s %s on %s failed: %s", ticker, candle, day.date(), exc)
        return _frame(collected, time_key="start_time", intraday=True)
