"""Option momentum factor on Unusual Whales straddles (research only).

[Unusual Whales fork] Replicates the core sort of Heston, Jones, Khorram, Li
and Mo, "Option Momentum" (Journal of Finance 2023) on a small US universe:

* Each month, on the monthly expiration day, every stock's at-the-money
  straddle on the next monthly expiry is bought at the close and held to
  expiry (data layer: :mod:`backtest.options.monthly_straddles`).
* Stocks are ranked on the *average* (not compounded) straddle return over a
  formation window, the paper's choice because single -100% months swamp
  compounded returns. Windows are lags 2-12 (the paper's main signal; lag 1
  reverses), 2-6, 1-12 and 1-6, plus lag 1 alone.
* Quintiles, equal weight. Long-short buys the top quintile's straddles and
  sells the bottom's; long-only holds the top quintile.
* Gross returns use mid prices. Net returns buy at the ask and sell at the bid
  on entry; straddles settle at intrinsic value, so there is no exit spread.
  ``half`` pays half of that (fills halfway between mid and the far side).
* Benchmark: the Goyal-Saretto (2009) volatility gap, straddle implied vol
  minus one-year realized vol. Cheap-vol names (low gap) are bought and
  rich-vol names sold.

No orders, no broker connectors: this module only reads UW market data.

CLI (inside the Vibe-Trading container)::

    python -m backtest.options.option_momentum plan [--tickers AAPL]
    python -m backtest.options.option_momentum panel --tickers AAPL --out DIR --yes
    python -m backtest.options.option_momentum run --out DIR --yes

``panel`` only builds the monthly straddles (no ranking), with the raw leg
quotes, for checking a ticker against UW by hand before a full ``run``.
"""

from __future__ import annotations

import argparse
import json
import logging
import math
from datetime import date as _date
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from backtest.options import monthly_straddles as ms

logger = logging.getLogger(__name__)

#: About 30 liquid US names: mega caps plus heavy single-stock option volume.
DEFAULT_UNIVERSE = [
    "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "AVGO", "AMD", "NFLX",
    "ORCL", "CRM", "ADBE", "INTC", "MU", "QCOM", "JPM", "BAC", "XOM", "WMT",
    "COST", "LLY", "UNH", "BA", "DIS", "UBER", "PLTR", "COIN", "MSTR", "SMCI",
]  # fmt: skip

DATA_START = "2024-01-04"  # first chain date the UW plan serves
HV_LOOKBACK_DAYS = 400  # calendar days of bars before the first entry, for one-year realized vol
DAILY_BAR_PAGE_DAYS = 365  # the UW candle loader pages a year of daily bars per call

#: (name, first lag, last lag, long the high signal?)
SIGNALS: List[Tuple[str, int, int, bool]] = [
    ("mom_2_12", 2, 12, True),
    ("mom_2_6", 2, 6, True),
    ("mom_1_12", 1, 12, True),
    ("mom_1_6", 1, 6, True),
    ("rev_1", 1, 1, True),
]
PRIMARY = "mom_2_12"


# ---------------------------------------------------------------------------
# Calendar without bars (for the call plan)
# ---------------------------------------------------------------------------


def _easter(year: int) -> pd.Timestamp:
    """Gregorian Easter Sunday (anonymous algorithm)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l_) // 451
    month = (h + l_ - 7 * m + 114) // 31
    day = ((h + l_ - 7 * m + 114) % 31) + 1
    return pd.Timestamp(year=year, month=month, day=day)


def planned_expirations(start: str, end: str) -> List[pd.Timestamp]:
    """Monthly expirations from the calendar alone.

    Only Good Friday and Juneteenth can fall on a third Friday, so those are
    the only holidays that move an expiration to Thursday.
    """
    out = []
    for period in pd.period_range(pd.Timestamp(start), pd.Timestamp(end), freq="M"):
        friday = ms.third_friday(period.year, period.month)
        shut = {_easter(period.year) - pd.Timedelta(days=2)}
        if period.year >= 2022:
            shut.add(pd.Timestamp(year=period.year, month=6, day=19))
        day = friday - pd.Timedelta(days=1) if friday in shut else friday
        if pd.Timestamp(start) <= day <= pd.Timestamp(end):
            out.append(day)
    return out


def call_plan(tickers: Sequence[str], start: str, end: str) -> Dict[str, Any]:
    """UW calls a run would make, net of the slice cache. Makes no calls."""
    expirations = planned_expirations(start, end)
    months = list(zip(expirations[:-1], expirations[1:]))
    total = cached = 0
    per_ticker: Dict[str, int] = {}
    for ticker in tickers:
        need = 0
        for entry, expiry in months:
            total += 1
            if ms.is_cached(ticker, entry.strftime("%Y-%m-%d"), expiry.strftime("%Y-%m-%d")):
                cached += 1
            else:
                need += 1
        per_ticker[ticker] = need
    bar_start = expirations[0] - pd.Timedelta(days=HV_LOOKBACK_DAYS) if expirations else pd.Timestamp(start)
    bar_end = expirations[-1] if expirations else pd.Timestamp(end)
    bar_pages = math.ceil(((bar_end - bar_start).days + 1) / DAILY_BAR_PAGE_DAYS)
    return {
        "tickers": len(tickers),
        "expirations": [d.strftime("%Y-%m-%d") for d in expirations],
        "holding_months": len(months),
        "first_entry": months[0][0].strftime("%Y-%m-%d") if months else None,
        "last_exit": months[-1][1].strftime("%Y-%m-%d") if months else None,
        "slice_calls_total": total,
        "slice_calls_cached": cached,
        "slice_calls_needed": total - cached,
        "bar_calls_per_ticker": bar_pages,
        "bar_calls_upper_bound": bar_pages * len(tickers),
        "calls_needed_upper_bound": total - cached + bar_pages * len(tickers),
        "per_ticker_slices_needed": per_ticker,
        "bar_window": [bar_start.strftime("%Y-%m-%d"), bar_end.strftime("%Y-%m-%d")],
    }


# ---------------------------------------------------------------------------
# Data collection
# ---------------------------------------------------------------------------


def collect(
    tickers: Sequence[str],
    start: str,
    end: str,
    *,
    fetch_rows: Optional[ms.SliceFetcher] = None,
    closes_by_ticker: Optional[Dict[str, pd.Series]] = None,
    progress_every: int = 25,
) -> Tuple[pd.DataFrame, Dict[str, pd.Series]]:
    """Fetch bars and slices; return the straddle panel and the closes.

    Args:
        tickers: Universe.
        start: First date (no earlier than the plan's chain history).
        end: Last date.
        fetch_rows: Slice fetcher override (tests).
        closes_by_ticker: Closes override (tests); fetched from UW otherwise.
        progress_every: Log every this many slices.
    """
    planned = planned_expirations(start, end)
    bar_start = (planned[0] - pd.Timedelta(days=HV_LOOKBACK_DAYS)).strftime("%Y-%m-%d") if planned else start
    closes: Dict[str, pd.Series] = {}
    for ticker in tickers:
        if closes_by_ticker is not None:
            closes[ticker] = closes_by_ticker.get(ticker, pd.Series(dtype=float))
        else:
            closes[ticker] = ms.daily_closes(ticker, bar_start, end)
    sessions = sorted(set().union(*[set(s.index) for s in closes.values() if not s.empty]))
    expirations = ms.monthly_expirations(sessions, start, end)
    if [d.normalize() for d in expirations] != [d.normalize() for d in planned[: len(expirations)]]:
        logger.warning("expirations from bars differ from the calendar plan: %s", expirations)
    rows: List[Dict[str, Any]] = []
    done = {"n": 0}

    def tick(ticker: str, entry: str) -> None:
        done["n"] += 1
        if progress_every and done["n"] % progress_every == 0:
            logger.info("slices %d (%s %s), UW calls so far %d", done["n"], ticker, entry, ms.CALLS_MADE["count"])

    for ticker in tickers:
        rows.extend(ms.build_ticker_panel(ticker, expirations, closes[ticker], fetch_rows=fetch_rows, progress=tick))
    return pd.DataFrame(rows), closes


# ---------------------------------------------------------------------------
# Signals
# ---------------------------------------------------------------------------


def ok_rows(panel: pd.DataFrame, spec: str) -> pd.DataFrame:
    """Priced straddles of one spec."""
    if panel.empty or "status" not in panel:
        return panel.iloc[0:0]
    return panel[(panel["spec"] == spec) & (panel["status"] == "ok")].copy()


def return_matrix(panel: pd.DataFrame, spec: str) -> pd.DataFrame:
    """Entries x tickers of gross (mid) straddle returns; NaN where none."""
    rows = ok_rows(panel, spec)
    all_entries = sorted(panel["entry"].dropna().unique()) if not panel.empty else []
    if rows.empty:
        return pd.DataFrame(index=all_entries)
    mat = rows.pivot_table(index="entry", columns="ticker", values="ret_mid", aggfunc="first")
    return mat.reindex(all_entries)


def momentum_signal(returns: pd.DataFrame, first_lag: int, last_lag: int, min_fraction: float = 1.0) -> pd.DataFrame:
    """Average return over lags ``first_lag..last_lag`` for each entry.

    Row ``t`` uses rows ``t-last_lag .. t-first_lag`` (lag 1 is the month that
    settled on this entry day). The paper requires a full window
    (``min_fraction=1``).
    """
    window = last_lag - first_lag + 1
    need = math.ceil(min_fraction * window)
    shifted = returns.shift(first_lag)
    mean = shifted.rolling(window, min_periods=need).mean()
    count = shifted.rolling(window, min_periods=1).count()
    # Rows before the first full window cannot be formed at all.
    mean.iloc[: last_lag] = np.nan
    return mean.where(count >= need)


def iv_hv_signal(panel: pd.DataFrame, closes: Dict[str, pd.Series], spec: str = "atm") -> pd.DataFrame:
    """Entries x tickers of straddle implied vol minus one-year realized vol."""
    rows = ok_rows(panel, spec)
    if rows.empty:
        return pd.DataFrame()
    values = []
    for _, row in rows.iterrows():
        series = closes.get(row["ticker"])
        hv = float("nan")
        if series is not None and not series.empty:
            rv = ms.realized_vol(series)
            entry = pd.Timestamp(row["entry"])
            if entry in rv.index:
                hv = float(rv.loc[entry])
        values.append({"entry": row["entry"], "ticker": row["ticker"], "gap": row["iv_straddle"] - hv})
    frame = pd.DataFrame(values)
    return frame.pivot_table(index="entry", columns="ticker", values="gap", aggfunc="first")


# ---------------------------------------------------------------------------
# Portfolios
# ---------------------------------------------------------------------------


def _buy(rows: pd.DataFrame, fill: float) -> pd.Series:
    """Long straddle return, paying ``fill`` of the way from mid to ask."""
    cost = 1.0 + fill * (rows["value_ask"] - 1.0)
    return rows["payoff"] / cost - 1.0


def _sell(rows: pd.DataFrame, fill: float) -> pd.Series:
    """Short straddle return, receiving ``fill`` of the way from mid to bid."""
    proceeds = 1.0 - fill * (1.0 - rows["value_bid"])
    return 1.0 - rows["payoff"] / proceeds


def quintile_portfolios(
    signal: pd.DataFrame,
    panel: pd.DataFrame,
    spec: str,
    *,
    long_high: bool = True,
    groups: int = 5,
    min_names: int = 10,
) -> pd.DataFrame:
    """Monthly quintile returns and long-short / long-only legs, gross and net.

    Args:
        signal: Entries x tickers; NaN means not ranked.
        panel: Straddle panel.
        spec: ``zd`` or ``atm``.
        long_high: Buy the high-signal quintile (else the low one).
        groups: Number of buckets.
        min_names: Skip months with fewer ranked names.

    Returns:
        One row per entry with ``q1..q5`` (gross, q5 = highest signal),
        ``long_*``, ``short_*`` and ``ls_*`` for gross/half/net fills, and
        ``n``, the names ranked.
    """
    rows = ok_rows(panel, spec).set_index(["entry", "ticker"])
    out = []
    for entry in signal.index:
        sig = signal.loc[entry].dropna()
        names = [t for t in sig.index if (entry, t) in rows.index]
        if len(names) < min_names:
            continue
        sig = sig[names]
        bucket = pd.qcut(sig.rank(method="first"), groups, labels=False) + 1
        month = rows.loc[[(entry, t) for t in names]].droplevel(0)
        record: Dict[str, Any] = {"entry": entry, "n": len(names)}
        for q in range(1, groups + 1):
            record[f"q{q}"] = float(month.loc[bucket[bucket == q].index, "ret_mid"].mean())
        top = month.loc[bucket[bucket == (groups if long_high else 1)].index]
        bottom = month.loc[bucket[bucket == (1 if long_high else groups)].index]
        for label, fill in (("gross", 0.0), ("half", 0.5), ("net", 1.0)):
            record[f"long_{label}"] = float(_buy(top, fill).mean())
            record[f"short_{label}"] = float(_sell(bottom, fill).mean())
            record[f"ls_{label}"] = record[f"long_{label}"] + record[f"short_{label}"]
        record["all_gross"] = float(month["ret_mid"].mean())
        record["all_net"] = float(_buy(month, 1.0).mean())
        out.append(record)
    return pd.DataFrame(out).set_index("entry") if out else pd.DataFrame()


# ---------------------------------------------------------------------------
# Statistics
# ---------------------------------------------------------------------------


def newey_west_t(x: Iterable[float], lags: int = 3) -> float:
    """t-statistic of the mean with Newey-West standard errors (the paper uses 3 lags)."""
    arr = np.asarray([v for v in x if pd.notna(v)], dtype=float)
    n = len(arr)
    if n < 3:
        return float("nan")
    e = arr - arr.mean()
    var = (e @ e) / n
    for lag in range(1, min(lags, n - 1) + 1):
        weight = 1.0 - lag / (lags + 1.0)
        var += 2.0 * weight * (e[lag:] @ e[:-lag]) / n
    se = math.sqrt(var / n) if var > 0 else float("nan")
    return float(arr.mean() / se) if se and se == se else float("nan")


def describe(x: pd.Series) -> Dict[str, Any]:
    """Monthly mean, NW t, volatility, annualized Sharpe, hit rate, extremes."""
    s = pd.Series(x).dropna()
    if s.empty:
        return {"months": 0}
    sd = float(s.std(ddof=1)) if len(s) > 1 else float("nan")
    return {
        "months": int(len(s)),
        "mean": float(s.mean()),
        "t_nw": newey_west_t(s),
        "sd": sd,
        "sharpe_ann": float(s.mean() / sd * math.sqrt(12.0)) if sd and sd == sd else float("nan"),
        "hit": float((s > 0).mean()),
        "worst": float(s.min()),
        "best": float(s.max()),
        "first": str(s.index.min()),
        "last": str(s.index.max()),
    }


def _rank_z(row: pd.Series) -> pd.Series:
    r = row.rank()
    return (r - r.mean()) / r.std(ddof=0) if r.std(ddof=0) > 0 else r * np.nan


def fama_macbeth(panel: pd.DataFrame, spec: str, regressors: Dict[str, pd.DataFrame]) -> Dict[str, Any]:
    """Monthly cross-sectional OLS of gross straddle returns on rank-z signals.

    Returns the average slope and its Newey-West t for each regressor, and the
    months used.
    """
    returns = return_matrix(panel, spec)
    slopes: Dict[str, List[float]] = {name: [] for name in regressors}
    months = []
    for entry in returns.index:
        y = returns.loc[entry]
        cols = {}
        for name, sig in regressors.items():
            if entry not in sig.index:
                break
            cols[name] = sig.loc[entry]
        else:
            frame = pd.DataFrame({"y": y, **cols}).dropna()
            if len(frame) < 10:
                continue
            X = np.column_stack([np.ones(len(frame))] + [_rank_z(frame[n]).to_numpy() for n in regressors])
            if np.isnan(X).any():
                continue
            beta, *_ = np.linalg.lstsq(X, frame["y"].to_numpy(), rcond=None)
            for i, name in enumerate(regressors, start=1):
                slopes[name].append(float(beta[i]))
            months.append(entry)
    return {
        "months": len(months),
        "first": months[0] if months else None,
        "last": months[-1] if months else None,
        "slopes": {
            name: {"mean": float(np.mean(v)) if v else float("nan"), "t_nw": newey_west_t(v)}
            for name, v in slopes.items()
        },
    }


def mean_cross_corr(a: pd.DataFrame, b: pd.DataFrame) -> float:
    """Average monthly Spearman correlation between two signals."""
    vals = []
    for entry in a.index.intersection(b.index):
        pair = pd.DataFrame({"a": a.loc[entry], "b": b.loc[entry]}).dropna()
        if len(pair) >= 10:
            vals.append(pair["a"].rank().corr(pair["b"].rank()))
    return float(np.mean(vals)) if vals else float("nan")


# ---------------------------------------------------------------------------
# Study
# ---------------------------------------------------------------------------


def study(panel: pd.DataFrame, closes: Dict[str, pd.Series]) -> Dict[str, Any]:
    """Every sort, both straddle specs, own and common samples."""
    result: Dict[str, Any] = {"specs": {}, "coverage": {}}
    status = panel.groupby(["spec", "status"]).size().reset_index(name="rows") if not panel.empty else pd.DataFrame()
    result["coverage"]["status_counts"] = status.to_dict(orient="records") if not status.empty else []
    tables: Dict[str, pd.DataFrame] = {}
    for spec in ("zd", "atm"):
        returns = return_matrix(panel, spec)
        signals = {name: momentum_signal(returns, lo, hi) for name, lo, hi, _ in SIGNALS}
        gap = iv_hv_signal(panel, closes)
        signals["iv_minus_hv"] = gap.reindex(index=returns.index, columns=returns.columns) if not gap.empty else gap
        primary_months = quintile_portfolios(signals[PRIMARY], panel, spec).index
        spec_out: Dict[str, Any] = {"sorts": {}, "common_sample": {}}
        for name, sig in signals.items():
            long_high = name != "iv_minus_hv"  # buy cheap vol: low implied-minus-realized
            ports = quintile_portfolios(sig, panel, spec, long_high=long_high)
            tables[f"{spec}_{name}"] = ports
            if ports.empty:
                spec_out["sorts"][name] = {"months": 0}
                continue
            entry_stats = {
                col: describe(ports[col])
                for col in ("ls_gross", "ls_half", "ls_net", "long_gross", "long_net", "short_gross", "short_net",
                            "all_gross", "all_net", "q1", "q2", "q3", "q4", "q5")
            }
            entry_stats["avg_names"] = float(ports["n"].mean())
            spec_out["sorts"][name] = entry_stats
            common = ports.loc[ports.index.intersection(primary_months)]
            spec_out["common_sample"][name] = {
                col: describe(common[col]) for col in ("ls_gross", "ls_net", "long_gross", "long_net")
            }
        mom, gap_sig = signals[PRIMARY], signals["iv_minus_hv"]
        ls_mom = tables[f"{spec}_{PRIMARY}"].get("ls_gross") if not tables[f"{spec}_{PRIMARY}"].empty else None
        ls_gap = tables[f"{spec}_iv_minus_hv"].get("ls_gross") if not tables[f"{spec}_iv_minus_hv"].empty else None
        spec_out["vs_iv_hv"] = {
            "signal_rank_corr": mean_cross_corr(mom, gap_sig) if not gap_sig.empty else float("nan"),
            "ls_return_corr": float(pd.concat([ls_mom, ls_gap], axis=1).dropna().corr().iloc[0, 1])
            if ls_mom is not None and ls_gap is not None
            else float("nan"),
            "fama_macbeth_both": fama_macbeth(panel, spec, {PRIMARY: mom, "cheap_vol": -gap_sig})
            if not gap_sig.empty
            else {},
            "fama_macbeth_mom_only": fama_macbeth(panel, spec, {PRIMARY: mom}),
        }
        result["specs"][spec] = spec_out
    result["tables"] = tables
    return result


def _fmt(value: Any, pct: bool = True) -> str:
    if value is None or (isinstance(value, float) and not value == value):
        return "n/a"
    return f"{value * 100:+.1f}%" if pct else f"{value:+.2f}"


def markdown_report(result: Dict[str, Any], plan: Dict[str, Any], panel: pd.DataFrame) -> str:
    """Plain-text summary of the main tables."""
    lines = [
        "# Option momentum on UW straddles",
        "",
        f"Universe {plan['tickers']} names; straddles {plan['first_entry']} to {plan['last_exit']}"
        f" ({plan['holding_months']} holding months).",
        "",
    ]
    names = {
        "mom_2_12": "Momentum, lags 2-12",
        "mom_2_6": "Momentum, lags 2-6",
        "mom_1_12": "Momentum, lags 1-12",
        "mom_1_6": "Momentum, lags 1-6",
        "rev_1": "Lag 1 only (reversal check)",
        "iv_minus_hv": "IV minus HV (long cheap vol)",
    }
    for spec, label in (("zd", "Zero-delta straddles (paper)"), ("atm", "1:1 straddles at the strike nearest spot")):
        sorts = result["specs"][spec]["sorts"]
        lines += [f"## {label}", "", "| Sort | Months | LS gross | t | LS half-spread | LS net | Long-only gross | Long-only net |",
                  "|---|---|---|---|---|---|---|---|"]
        for key, title in names.items():
            s = sorts.get(key, {})
            if not s or s.get("ls_gross", {}).get("months", 0) == 0:
                lines.append(f"| {title} | 0 | | | | | | |")
                continue
            lines.append(
                f"| {title} | {s['ls_gross']['months']} | {_fmt(s['ls_gross']['mean'])} | {_fmt(s['ls_gross']['t_nw'], False)}"
                f" | {_fmt(s['ls_half']['mean'])} | {_fmt(s['ls_net']['mean'])} | {_fmt(s['long_gross']['mean'])}"
                f" | {_fmt(s['long_net']['mean'])} |"
            )
        lines.append("")
    return "\n".join(lines)


def audit_lines(panel: pd.DataFrame) -> List[str]:
    """One readable line per priced 1:1 straddle, for checking against UW by hand."""
    lines = ["# Straddle audit (1:1 at the strike nearest spot)", "",
             "Entry and expiry are UW end-of-day quotes; payoff is intrinsic value at the expiry close.", ""]
    rows = ok_rows(panel, "atm")
    for _, row in rows.sort_values(["ticker", "entry"]).iterrows():
        cost = row["call_ask"] + row["put_ask"]
        mid = row["cost_mid_per_unit"]
        intrinsic = max(row["spot_exit"] - row["strike"], 0.0) + max(row["strike"] - row["spot_exit"], 0.0)
        lines.append(
            f"- {row['ticker']} {row['entry']} -> {row['expiry']}: strike {row['strike']:g}, spot {row['spot']:.2f}"
            f" -> {row['spot_exit']:.2f}; call {row['call_bid']:.2f}/{row['call_ask']:.2f},"
            f" put {row['put_bid']:.2f}/{row['put_ask']:.2f}; mid cost {mid:.2f}, ask cost {cost:.2f},"
            f" payoff {intrinsic:.2f}; return {row['ret_mid'] * 100:+.1f}% at mid,"
            f" {(intrinsic / cost - 1.0) * 100:+.1f}% at ask"
        )
    gaps = panel[panel["status"] != "ok"] if not panel.empty else panel
    if not gaps.empty:
        lines += ["", "## Months without a straddle", ""]
        for _, row in gaps.iterrows():
            lines.append(f"- {row['ticker']} {row['entry']} ({row.get('spec', '')}): {row['status']}")
    return lines


def build_panel(tickers: Sequence[str], start: str, end: str, out_dir: Path) -> Dict[str, Any]:
    """Collect only; write ``panel.csv``, ``closes.csv`` and ``audit.md``."""
    before = ms.CALLS_MADE["count"]
    panel, closes = collect(tickers, start, end)
    out_dir.mkdir(parents=True, exist_ok=True)
    panel.to_csv(out_dir / "panel.csv", index=False)
    pd.DataFrame(closes).to_csv(out_dir / "closes.csv")
    (out_dir / "audit.md").write_text("\n".join(audit_lines(panel)) + "\n")
    counts = panel.groupby(["spec", "status"]).size().to_dict() if not panel.empty else {}
    return {
        "rows": int(len(panel)),
        "status_counts": {f"{k[0]}:{k[1]}": int(v) for k, v in counts.items()},
        "slice_calls_made": ms.CALLS_MADE["count"] - before,
        "rate_headers": dict(ms.RATE_HEADERS),
    }


def run(tickers: Sequence[str], start: str, end: str, out_dir: Path) -> Dict[str, Any]:
    """Collect, study, and write ``panel.csv``, ``portfolios_*.csv``, ``summary.json`` and ``report.md``."""
    plan = call_plan(tickers, start, end)
    before = ms.CALLS_MADE["count"]
    panel, closes = collect(tickers, start, end)
    result = study(panel, closes)
    out_dir.mkdir(parents=True, exist_ok=True)
    panel.to_csv(out_dir / "panel.csv", index=False)
    for name, table in result.pop("tables").items():
        if not table.empty:
            table.to_csv(out_dir / f"portfolios_{name}.csv")
    closes_frame = pd.DataFrame(closes)
    closes_frame.to_csv(out_dir / "closes.csv")
    result["plan"] = plan
    result["slice_calls_made"] = ms.CALLS_MADE["count"] - before
    result["rate_headers"] = dict(ms.RATE_HEADERS)
    (out_dir / "summary.json").write_text(json.dumps(result, indent=2, default=str))
    (out_dir / "report.md").write_text(markdown_report(result, plan, panel))
    return result


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name in ("plan", "panel", "run"):
        p = sub.add_parser(name)
        p.add_argument("--tickers", default=",".join(DEFAULT_UNIVERSE))
        p.add_argument("--start", default=DATA_START)
        p.add_argument("--end", default=_date.today().strftime("%Y-%m-%d"))
        if name in ("panel", "run"):
            p.add_argument("--out", required=True)
            p.add_argument("--yes", action="store_true", help="confirm the call plan")
    args = parser.parse_args(argv)
    tickers = [t.strip().upper() for t in args.tickers.split(",") if t.strip()]
    plan = call_plan(tickers, args.start, args.end)
    if args.cmd == "plan":
        print(json.dumps(plan, indent=2))
        return 0
    if not args.yes:
        print(json.dumps(plan, indent=2))
        print("add --yes to make these calls")
        return 2
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    if args.cmd == "panel":
        print(json.dumps(build_panel(tickers, args.start, args.end, Path(args.out)), indent=2))
        return 0
    result = run(tickers, args.start, args.end, Path(args.out))
    print(json.dumps({k: result[k] for k in ("slice_calls_made", "rate_headers")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
