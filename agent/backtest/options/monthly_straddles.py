"""Monthly at-the-money straddle returns on Unusual Whales chains.

[Unusual Whales fork] Data layer for the option momentum study (Heston, Jones,
Khorram, Li and Mo, "Option Momentum", Journal of Finance 2023). On each
monthly expiration day a straddle on the next monthly expiry is priced from the
end-of-day NBBO and held to that expiry, where it settles at intrinsic value
from the day's close.

One UW call per ticker and month fetches only the contracts that matter:

  GET /api/stock/{ticker}/option-contracts?date=<expiration day>&expiry=<next monthly>
      &order=atm_proximity&direction=asc&limit=100

that is, the 100 contracts of that one expiry nearest the money (about 50
strikes, calls and puts). A full dated chain instead costs one call per 500
contracts, about 14 calls per day for a large name. Each answer is cached as
gzip CSV under ``~/.vibe-trading/cache/uw_monthly_slices/<TICKER>/`` so reruns
cost nothing. (The image has no pyarrow, so the cache is CSV like
``uw_chain``'s, not parquet.)

Two straddles come out of each slice:

* ``zd``: the paper's zero-delta straddle. The call/put pair whose call delta
  is closest to 0.5 (0.25 to 0.75 allowed), with dollar weights proportional
  to ``-delta_put * C`` on the call and ``delta_call * P`` on the put.
* ``atm``: one call plus one put at the strike nearest the spot, the
  ``options_backtest`` "atm" mode.

Each must have a positive mid and positive open interest on both legs and a
bid-ask spread no wider than half its mid value (the paper's filter);
otherwise the next candidate is tried.

Spot: UW daily bars are split-adjusted backward, while a slice's strikes are
in the units of its own day. The split factor between them is read from
put-call parity on the slice and snapped to a whole split ratio, so the entry
spot and the expiry close are both in the slice's units.

Every straddle is scaled to cost 1.0 at mid, so ``payoff`` is the gross
return multiple and the bid/ask values give the cost of crossing the spread.
"""

from __future__ import annotations

import logging
import math
import time
from datetime import date as _date
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence

import numpy as np
import pandas as pd

from backtest.options import uw_chain

logger = logging.getLogger(__name__)

SLICE_LIMIT = 100
CACHE_VERSION = "v1"
CACHE_DIRNAME = "uw_monthly_slices"
RISK_FREE = 0.045  # only used to read split factors from parity and to back out IV
CALL_DELTA_RANGE = (0.25, 0.75)
MAX_SPREAD_FRACTION = 0.5
# Splits and reverse splits the factor check snaps to.
SPLIT_RATIOS = sorted({r for base in (1, 2, 3, 4, 5, 6, 8, 10, 15, 20, 25, 30, 40, 50) for r in (base, 1.0 / base)})
SPLIT_TOLERANCE = 0.06

SliceFetcher = Callable[[str, str, str, str], List[Dict[str, Any]]]

# Last UW rate-limit headers seen, for reporting.
RATE_HEADERS: Dict[str, str] = {}
CALLS_MADE = {"count": 0}


# ---------------------------------------------------------------------------
# Calendar
# ---------------------------------------------------------------------------


def third_friday(year: int, month: int) -> pd.Timestamp:
    """Third Friday of a month."""
    first = pd.Timestamp(year=year, month=month, day=1)
    offset = (4 - first.weekday()) % 7  # Friday is weekday 4
    return first + pd.Timedelta(days=offset + 14)


def monthly_expirations(sessions: Iterable[pd.Timestamp], start: str, end: str) -> List[pd.Timestamp]:
    """Monthly expiration days inside ``[start, end]``.

    The third Friday, or the session before it when the market is shut that
    Friday (Good Friday 2025-04-18, Juneteenth 2026-06-19). Months the session
    list does not reach yet are left out.

    Args:
        sessions: Trading days (from daily bars).
        start: First date ``YYYY-MM-DD``.
        end: Last date ``YYYY-MM-DD``.

    Returns:
        Expiration days, oldest first.
    """
    days = pd.DatetimeIndex(sorted(pd.Timestamp(d).normalize() for d in sessions))
    if days.empty:
        return []
    out: List[pd.Timestamp] = []
    for period in pd.period_range(pd.Timestamp(start), pd.Timestamp(end), freq="M"):
        friday = third_friday(period.year, period.month)
        if friday > days.max() or friday < pd.Timestamp(start) or friday > pd.Timestamp(end):
            continue
        prior = days[days <= friday]
        if prior.empty or (friday - prior[-1]).days > 3:
            continue
        out.append(prior[-1])
    return out


# ---------------------------------------------------------------------------
# Fetch and cache
# ---------------------------------------------------------------------------


def cache_root() -> Path:
    """Directory holding cached slices, one sub-folder per ticker."""
    return uw_chain.cache_root().parent / CACHE_DIRNAME


def _cache_path(ticker: str, quote_date: str, expiry: str) -> Path:
    return cache_root() / ticker / f"{quote_date}_{expiry}.{CACHE_VERSION}.csv.gz"


def is_cached(ticker: str, quote_date: str, expiry: str) -> bool:
    """Whether a slice is already on disk (an empty answer counts)."""
    path = _cache_path(uw_chain.to_uw_ticker(ticker), quote_date, expiry)
    return path.is_file() or path.with_suffix(".empty").is_file()


def fetch_slice_rows(ticker: str, quote_date: str, expiry: str, key: str) -> List[Dict[str, Any]]:
    """One UW call: ``expiry``'s contracts nearest the money on ``quote_date``."""
    import requests

    from backtest.loaders._http import throttled_get

    params = {
        "date": quote_date,
        "expiry": expiry,
        "order": "atm_proximity",
        "direction": "asc",
        "limit": str(SLICE_LIMIT),
    }
    label = f"{ticker} {quote_date} exp {expiry}"
    response = None
    for attempt in range(uw_chain.RETRIES + 1):
        try:
            CALLS_MADE["count"] += 1
            response = throttled_get(
                uw_chain.CHAIN_URL.format(ticker=ticker),
                host_key=uw_chain.HOST_KEY,
                min_interval=uw_chain._min_interval(),
                params=params,
                headers={"Authorization": f"Bearer {key}", "Accept": "application/json"},
                timeout=30.0,
            )
        except requests.RequestException as exc:
            if attempt == uw_chain.RETRIES:
                raise uw_chain.ChainAccessError(f"UW slice {label}: {exc}") from exc
            time.sleep(2.0 * (attempt + 1))
            continue
        if response.status_code == 429 or response.status_code >= 500:
            if attempt < uw_chain.RETRIES:
                time.sleep(5.0 * (attempt + 1))
                continue
        break
    RATE_HEADERS.update({k: v for k, v in response.headers.items() if k.lower().startswith("x-uw-")})
    if response.status_code in (401, 403, 404, 422):
        try:
            detail = response.json().get("message") or response.text
        except (ValueError, AttributeError):
            detail = response.text
        raise uw_chain.ChainAccessError(f"UW slice {label}: HTTP {response.status_code}: {str(detail)[:300]}")
    try:
        response.raise_for_status()
    except requests.HTTPError as exc:
        raise uw_chain.ChainAccessError(f"UW slice {label}: {exc}") from exc
    payload = response.json()
    data = payload.get("data") if isinstance(payload, dict) else None
    return [row for row in data if isinstance(row, dict)] if isinstance(data, list) else []


def load_slice(
    ticker: str,
    quote_date: str,
    expiry: str,
    *,
    key: Optional[str] = None,
    use_cache: bool = True,
    fetch_rows: Optional[SliceFetcher] = None,
) -> pd.DataFrame:
    """One ticker-month slice in ``uw_chain.CHAIN_COLUMNS``, from cache when possible.

    An empty answer is remembered with a ``.empty`` marker so it is not asked
    again. Raises :class:`uw_chain.ChainAccessError` when UW refuses.
    """
    ticker = uw_chain.to_uw_ticker(ticker)
    path = _cache_path(ticker, quote_date, expiry)
    marker = path.with_suffix(".empty")
    if use_cache:
        if marker.is_file():
            return pd.DataFrame(columns=uw_chain.CHAIN_COLUMNS)
        cached = uw_chain._read_cache(path)
        if cached is not None:
            return cached
    key = key if key is not None else uw_chain.api_key()
    if not key and fetch_rows is None:
        raise uw_chain.ChainAccessError(f"{uw_chain.API_KEY_ENV} is not set")
    rows = (fetch_rows or fetch_slice_rows)(ticker, quote_date, expiry, key)
    frame = uw_chain.rows_to_frame(rows, ticker, quote_date)
    if use_cache and pd.Timestamp(quote_date).date() < _date.today():
        if frame.empty:
            try:
                marker.parent.mkdir(parents=True, exist_ok=True)
                marker.touch()
            except OSError as exc:
                logger.warning("could not mark empty slice %s: %s", marker, exc)
        else:
            uw_chain._write_cache(path, frame)
    return frame


def daily_closes(ticker: str, start: str, end: str) -> pd.Series:
    """Split-adjusted daily closes from the fork's UW candle loader (cached)."""
    from backtest.loaders.unusualwhales_loader import DataLoader

    code = f"{uw_chain.to_uw_ticker(ticker)}.US"
    frames = DataLoader().fetch([code], start, end, interval="1D")
    frame = frames.get(code)
    if frame is None or frame.empty:
        return pd.Series(dtype=float)
    closes = frame["close"].astype(float)
    closes.index = pd.DatetimeIndex(closes.index).normalize()
    return closes[~closes.index.duplicated(keep="last")].sort_index()


# ---------------------------------------------------------------------------
# Straddles
# ---------------------------------------------------------------------------


def only_expiry(slice_df: pd.DataFrame, expiry: pd.Timestamp) -> pd.DataFrame:
    """Rows of the one expiry asked for (UW's ``expiry`` filter is not trusted blindly).

    A holiday-shifted monthly can carry the Friday date in its OCC symbol, so
    a one-day gap is accepted when no exact match exists.
    """
    if slice_df.empty:
        return slice_df
    exp = pd.to_datetime(slice_df["expiration"]).dt.normalize()
    exact = slice_df[exp == expiry.normalize()]
    if not exact.empty:
        return exact
    return slice_df[(exp - expiry.normalize()).abs() <= pd.Timedelta(days=1)]


def _pairs(slice_df: pd.DataFrame) -> pd.DataFrame:
    """Calls and puts side by side on each strike."""
    cols = ["strike", "bid", "ask", "delta", "implied_volatility", "open_interest"]
    calls = slice_df[slice_df["option_type"] == "c"][cols].set_index("strike")
    puts = slice_df[slice_df["option_type"] == "p"][cols].set_index("strike")
    pairs = calls.join(puts, how="inner", lsuffix="_c", rsuffix="_p").reset_index()
    pairs["mid_c"] = (pairs["bid_c"] + pairs["ask_c"]) / 2.0
    pairs["mid_p"] = (pairs["bid_p"] + pairs["ask_p"]) / 2.0
    return pairs


def parity_spot(pairs: pd.DataFrame, years: float, rate: float = RISK_FREE, n: int = 5) -> float:
    """Spot implied by put-call parity, median over the strikes nearest the money."""
    ok = pairs[(pairs["mid_c"] > 0) & (pairs["mid_p"] > 0)]
    if ok.empty:
        return float("nan")
    implied = ok["mid_c"] - ok["mid_p"] + ok["strike"] * math.exp(-rate * years)
    rough = float(implied.median())
    nearest = ok.assign(gap=(ok["strike"] - rough).abs()).nsmallest(n, "gap")
    return float((nearest["mid_c"] - nearest["mid_p"] + nearest["strike"] * math.exp(-rate * years)).median())


def split_factor(parity: float, adjusted_close: float) -> Optional[float]:
    """Snap ``parity / adjusted_close`` to a split ratio, or ``None`` when it fits none."""
    if not (parity > 0 and adjusted_close > 0):
        return None
    raw = parity / adjusted_close
    best = min(SPLIT_RATIOS, key=lambda r: abs(math.log(raw / r)))
    return best if abs(raw / best - 1.0) <= SPLIT_TOLERANCE else None


def _bs_price(spot: float, strike: float, years: float, vol: float, rate: float, call: bool) -> float:
    from math import erf, exp, log, sqrt

    def ncdf(x: float) -> float:
        return 0.5 * (1.0 + erf(x / sqrt(2.0)))

    d1 = (log(spot / strike) + (rate + 0.5 * vol * vol) * years) / (vol * sqrt(years))
    d2 = d1 - vol * sqrt(years)
    if call:
        return spot * ncdf(d1) - strike * exp(-rate * years) * ncdf(d2)
    return strike * exp(-rate * years) * ncdf(-d2) - spot * ncdf(-d1)


def straddle_iv(price: float, spot: float, strike: float, years: float, rate: float = RISK_FREE) -> float:
    """Black-Scholes volatility that prices a 1:1 straddle at ``price`` (bisection)."""
    if not (price > 0 and spot > 0 and strike > 0 and years > 0):
        return float("nan")
    lo, hi = 1e-4, 5.0

    def value(vol: float) -> float:
        return _bs_price(spot, strike, years, vol, rate, True) + _bs_price(spot, strike, years, vol, rate, False)

    if value(lo) > price or value(hi) < price:
        return float("nan")
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if value(mid) < price:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def _valid(pair: pd.Series) -> bool:
    return bool(
        pair["mid_c"] > 0
        and pair["mid_p"] > 0
        and pair["bid_c"] >= 0
        and pair["bid_p"] >= 0
        and (pair["open_interest_c"] or 0) > 0
        and (pair["open_interest_p"] or 0) > 0
    )


def _price_record(pair: pd.Series, n_call: float, n_put: float, spot_exit: float) -> Optional[Dict[str, float]]:
    """Scale quantities to cost 1.0 at mid; payoff and bid/ask values in those units."""
    mid = n_call * pair["mid_c"] + n_put * pair["mid_p"]
    if not mid > 0:
        return None
    n_call, n_put = n_call / mid, n_put / mid
    ask = n_call * pair["ask_c"] + n_put * pair["ask_p"]
    bid = n_call * pair["bid_c"] + n_put * pair["bid_p"]
    if ask - bid > MAX_SPREAD_FRACTION:  # spread wider than half the mid value
        return None
    strike = float(pair["strike"])
    payoff = n_call * max(spot_exit - strike, 0.0) + n_put * max(strike - spot_exit, 0.0)
    return {
        "strike": strike,
        # Raw end-of-day quotes per contract, for auditing against UW by hand.
        "call_bid": float(pair["bid_c"]),
        "call_ask": float(pair["ask_c"]),
        "put_bid": float(pair["bid_p"]),
        "put_ask": float(pair["ask_p"]),
        "contracts_call": float(n_call * mid),
        "contracts_put": float(n_put * mid),
        "cost_mid_per_unit": float(mid),
        "w_call": n_call * pair["mid_c"],
        "w_put": n_put * pair["mid_p"],
        "value_ask": float(ask),
        "value_bid": float(bid),
        "payoff": float(payoff),
        "call_delta": float(pair["delta_c"]),
        "put_delta": float(pair["delta_p"]),
        "call_iv": float(pair["implied_volatility_c"]) if pd.notna(pair["implied_volatility_c"]) else float("nan"),
        "put_iv": float(pair["implied_volatility_p"]) if pd.notna(pair["implied_volatility_p"]) else float("nan"),
        "oi_call": float(pair["open_interest_c"]),
        "oi_put": float(pair["open_interest_p"]),
    }


def zero_delta_straddle(pairs: pd.DataFrame, spot_exit: float) -> Optional[Dict[str, float]]:
    """The paper's straddle: call delta nearest 0.5, weights -dP*C and dC*P."""
    lo, hi = CALL_DELTA_RANGE
    cands = pairs[(pairs["delta_c"] >= lo) & (pairs["delta_c"] <= hi) & (pairs["delta_p"] < 0)]
    cands = cands.assign(gap=(cands["delta_c"] - 0.5).abs()).sort_values("gap")
    for _, pair in cands.iterrows():
        if not _valid(pair):
            continue
        # Dollar weights -dP*C (call) and dC*P (put) mean contract counts -dP and dC.
        record = _price_record(pair, -float(pair["delta_p"]), float(pair["delta_c"]), spot_exit)
        if record is not None:
            return record
    return None


def atm_straddle(pairs: pd.DataFrame, spot: float, spot_exit: float) -> Optional[Dict[str, float]]:
    """One call plus one put at the strike nearest the spot."""
    cands = pairs.assign(gap=(pairs["strike"] - spot).abs()).sort_values("gap")
    for _, pair in cands.iterrows():
        if not _valid(pair):
            continue
        record = _price_record(pair, 1.0, 1.0, spot_exit)
        if record is not None:
            return record
    return None


def straddle_rows(
    ticker: str,
    entry: pd.Timestamp,
    expiry: pd.Timestamp,
    slice_df: pd.DataFrame,
    closes: pd.Series,
) -> List[Dict[str, Any]]:
    """Both straddle specs for one ticker-month, or a single ``status`` row explaining a gap."""
    base: Dict[str, Any] = {
        "ticker": ticker,
        "entry": entry.strftime("%Y-%m-%d"),
        "expiry": expiry.strftime("%Y-%m-%d"),
        "dte": int((expiry - entry).days),
    }
    slice_df = only_expiry(slice_df, expiry)
    if slice_df.empty:
        return [{**base, "spec": "none", "status": "no_quotes"}]
    if entry not in closes.index or expiry not in closes.index:
        return [{**base, "spec": "none", "status": "no_close"}]
    years = (expiry - entry).days / 365.0
    pairs = _pairs(slice_df)
    parity = parity_spot(pairs, years)
    factor = split_factor(parity, float(closes[entry]))
    if factor is None:
        return [{**base, "spec": "none", "status": "spot_mismatch", "parity_spot": parity}]
    spot = float(closes[entry]) * factor
    spot_exit = float(closes[expiry]) * factor
    shared = {
        **base,
        "spot": spot,
        "spot_exit": spot_exit,
        "split_factor": factor,
        "parity_gap": parity / spot - 1.0,
        "stock_ret": spot_exit / spot - 1.0,
    }
    out: List[Dict[str, Any]] = []
    atm = atm_straddle(pairs, spot, spot_exit)
    iv_straddle = float("nan")
    if atm is not None:
        # Implied vol of the 1:1 straddle at its strike, from its mid price.
        row = pairs[pairs["strike"] == atm["strike"]].iloc[0]
        iv_straddle = straddle_iv(float(row["mid_c"] + row["mid_p"]), spot, atm["strike"], years)
    for spec, record in (("zd", zero_delta_straddle(pairs, spot_exit)), ("atm", atm)):
        if record is None:
            out.append({**shared, "spec": spec, "status": "no_valid_pair"})
            continue
        out.append(
            {
                **shared,
                **record,
                "spec": spec,
                "status": "ok",
                "iv_straddle": iv_straddle,
                "ret_mid": record["payoff"] - 1.0,
            }
        )
    return out


def build_ticker_panel(
    ticker: str,
    expirations: Sequence[pd.Timestamp],
    closes: pd.Series,
    *,
    key: Optional[str] = None,
    fetch_rows: Optional[SliceFetcher] = None,
    progress: Optional[Callable[[str, str], None]] = None,
) -> List[Dict[str, Any]]:
    """Straddle rows for every consecutive pair of monthly expirations."""
    rows: List[Dict[str, Any]] = []
    for entry, expiry in zip(expirations[:-1], expirations[1:]):
        entry_s, expiry_s = entry.strftime("%Y-%m-%d"), expiry.strftime("%Y-%m-%d")
        try:
            slice_df = load_slice(ticker, entry_s, expiry_s, key=key, fetch_rows=fetch_rows)
        except uw_chain.ChainAccessError as exc:
            logger.warning("%s", exc)
            rows.append(
                {"ticker": ticker, "entry": entry_s, "expiry": expiry_s, "spec": "none", "status": f"error: {exc}"}
            )
            continue
        rows.extend(straddle_rows(ticker, entry, expiry, slice_df, closes))
        if progress is not None:
            progress(ticker, entry_s)
    return rows


def realized_vol(closes: pd.Series, window: int = 252, min_obs: int = 200) -> pd.Series:
    """Annualized rolling volatility of daily log returns (Goyal-Saretto's one-year HV)."""
    rets = np.log(closes).diff()
    return rets.rolling(window, min_periods=min_obs).std() * math.sqrt(252.0)
