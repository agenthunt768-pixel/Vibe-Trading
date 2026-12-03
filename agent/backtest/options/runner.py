"""Run an Optopsy options simulation for a run directory and save UI artifacts.

[Unusual Whales fork] Optopsy (https://github.com/goldspanlabs/optopsy) is an
optional add-on under AGPL-3.0. Nothing here copies its code; it is imported at
run time only, and every entry point reports how to install it when it is
missing (``pip install "vibe-trading-ai[options]"`` or
``scripts/install_options_addon.sh``). This module is MIT like the rest of the
fork.

``run_dir/config.json``::

    {
      "underlying": "GLD.US",           # or "codes": ["GLD.US"]
      "start_date": "2026-01-02",
      "end_date": "2026-11-28",
      "strategy": "short_strangles",    # any Optopsy strategy name
      "params": {                       # passed to the strategy
        "max_entry_dte": 30, "exit_dte": 7,
        "leg1_delta": {"target": 0.16, "min": 0.10, "max": 0.22},
        "leg2_delta": {"target": 0.16, "min": 0.10, "max": 0.22}
      },
      "capital": 100000, "quantity": 1, "max_positions": 1,
      "selector": "nearest", "commission_per_contract": 0.65,
      "strike_selection": "delta",      # straddles default to "atm"
      "min_entry_dte": 1                # default 1 when exit_dte is 0
    }

Straddles default to ``strike_selection: "atm"``: both legs open at the
strike nearest the day's close, whatever the deltas (Optopsy's per-leg delta
targets rarely land a call and a put on one strike). Contracts UW does not
quote on their expiry day are settled at intrinsic value from the close.

Artifacts (the same files the web UI reads for signal backtests):

* ``artifacts/equity.csv``: one row per session, realized P&L only (Optopsy
  books a trade when it closes, so open positions are not marked to market).
* ``artifacts/trades.csv``: an entry row and an exit row per trade.
* ``artifacts/metrics.csv``: the fork's standard metric set plus options
  fields (``options_*``).
* ``artifacts/options_trade_log.csv``: Optopsy's own trade log.
* ``artifacts/options_summary.json``: Optopsy's summary dict.
* ``req.json`` (when absent) so the run list shows the symbol and window.
"""

from __future__ import annotations

import csv
import importlib
import json
import logging
import math
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import pandas as pd

from backtest.options import uw_chain

logger = logging.getLogger(__name__)

OPTOPSY_INSTALL_HINT = (
    "Optopsy is not installed. It is an optional add-on (AGPL-3.0). Install it "
    "with `scripts/install_options_addon.sh` (or `pip install --no-deps "
    "optopsy==2.4.2 && pip install empyrical-reloaded==0.7.3 "
    "pandas-ta-classic==0.3.78`). Optopsy needs Python 3.12 or 3.13."
)

#: Default ceiling on entry DTE when the config gives none. Optopsy's own
#: default (90) would pull far more chain than most strategies use.
DEFAULT_MAX_ENTRY_DTE = 45
#: Most sessions one run may fetch (about one year of trading days).
MAX_SESSIONS = 260
#: Strategies whose call and put share one strike; they default to the ATM
#: strike at entry instead of per-leg delta targets (see :func:`mark_atm`).
ATM_STRATEGIES = frozenset({"long_straddles", "short_straddles"})
ATM_DELTA_WINDOW = {"target": 0.5, "min": 0.45, "max": 0.55}
_SIMULATE_KEYS = ("capital", "quantity", "max_positions", "multiplier", "selector")
_DTE_PARAM_KEYS = ("max_entry_dte", "back_dte_max", "front_dte_max")


class OptionsBacktestError(ValueError):
    """Config or data problem reported back to the caller as an error."""


def optopsy_module() -> Any:
    """Import Optopsy, or raise :class:`OptionsBacktestError` with the install hint."""
    try:
        return importlib.import_module("optopsy")
    except ImportError as exc:
        raise OptionsBacktestError(OPTOPSY_INSTALL_HINT) from exc


def optopsy_available() -> bool:
    """Whether Optopsy can be imported in this interpreter."""
    try:
        optopsy_module()
    except OptionsBacktestError:
        return False
    return True


def strategy_names() -> List[str]:
    """Strategy function names Optopsy exports, empty when it is missing."""
    try:
        strategies = importlib.import_module("optopsy.strategies")
    except ImportError:
        return []
    return [name for name in getattr(strategies, "__all__", []) if name != "Side" and not name.startswith("_")]


# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------


def _underlying(config: Dict[str, Any]) -> str:
    raw = config.get("underlying")
    if not raw:
        codes = config.get("codes") or []
        if isinstance(codes, str):
            codes = [codes]
        if len(codes) != 1:
            raise OptionsBacktestError("config.json needs one 'underlying' (e.g. \"GLD.US\") or a one-item 'codes' list")
        raw = codes[0]
    code = str(raw).strip().upper()
    return code if code.endswith(".US") else f"{code}.US"


def parse_config(config: Dict[str, Any]) -> Dict[str, Any]:
    """Validate ``config.json`` and fill defaults.

    Returns:
        Normalized settings: ``code``, ``ticker``, ``start_date``,
        ``end_date``, ``strategy``, ``params``, ``simulate`` kwargs and
        ``max_dte`` for the chain fetch.

    Raises:
        OptionsBacktestError: On a missing or invalid field.
    """
    code = _underlying(config)
    try:
        start = pd.Timestamp(str(config["start_date"])).normalize()
        end = pd.Timestamp(str(config["end_date"])).normalize()
    except KeyError as exc:
        raise OptionsBacktestError(f"config.json missing {exc.args[0]!r} (YYYY-MM-DD)") from exc
    except ValueError as exc:
        raise OptionsBacktestError(f"bad date in config.json: {exc}") from exc
    if start > end:
        raise OptionsBacktestError("start_date is after end_date")

    strategy = str(config.get("strategy") or "").strip()
    if not strategy:
        raise OptionsBacktestError("config.json missing 'strategy' (an Optopsy strategy name such as short_puts)")
    if not isinstance(config.get("params") or {}, dict):
        raise OptionsBacktestError("'params' must be an object")
    params = dict(config.get("params") or {})
    params.setdefault("max_entry_dte", DEFAULT_MAX_ENTRY_DTE)
    per_contract = config.get("commission_per_contract")
    if per_contract is not None and "commission" not in params:
        params["commission"] = float(per_contract)

    simulate: Dict[str, Any] = {"capital": 100_000.0, "quantity": 1, "max_positions": 1, "selector": "nearest"}
    for key in _SIMULATE_KEYS:
        if key in config and config[key] is not None:
            simulate[key] = config[key]
    simulate["capital"] = float(simulate["capital"])

    strike_selection = str(
        config.get("strike_selection") or ("atm" if strategy in ATM_STRATEGIES else "delta")
    ).lower()
    if strike_selection not in ("atm", "delta"):
        raise OptionsBacktestError("strike_selection must be 'atm' or 'delta'")
    if strike_selection == "atm" and strategy not in ATM_STRATEGIES:
        raise OptionsBacktestError(
            f"strike_selection 'atm' works with {', '.join(sorted(ATM_STRATEGIES))}; use leg deltas for {strategy}"
        )
    min_entry_dte = config.get("min_entry_dte")
    if min_entry_dte is None:
        # Holding to expiry (exit_dte 0): never open on the expiry day itself.
        min_entry_dte = 1 if int(params.get("exit_dte", 0)) == 0 else 0
    min_entry_dte = int(min_entry_dte)
    if strike_selection == "atm":
        # Every candidate strike is relabeled to delta 0.50 (ATM) or not, so
        # the legs' delta window only has to admit 0.50.
        for leg in ("leg1_delta", "leg2_delta"):
            params[leg] = dict(ATM_DELTA_WINDOW)

    max_dte = max(int(params[k]) for k in _DTE_PARAM_KEYS if params.get(k) is not None)
    return {
        "strike_selection": strike_selection,
        "min_entry_dte": min_entry_dte,
        "code": code,
        "ticker": uw_chain.to_uw_ticker(code),
        "start_date": start.strftime("%Y-%m-%d"),
        "end_date": end.strftime("%Y-%m-%d"),
        "strategy": strategy,
        "params": params,
        "simulate": simulate,
        "max_dte": max_dte,
    }


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------


def underlying_bars(code: str, start_date: str, end_date: str) -> pd.DataFrame:
    """Daily OHLCV from the UW candle loader; empty when unavailable."""
    try:
        from backtest.loaders.unusualwhales_loader import DataLoader

        frames = DataLoader().fetch([code], start_date, end_date, interval="1D")
    except Exception as exc:  # noqa: BLE001 - bars only enrich the chain and the chart
        logger.warning("underlying bars for %s unavailable: %s", code, exc)
        return pd.DataFrame()
    frame = frames.get(code)
    if frame is None or frame.empty:
        return pd.DataFrame()
    frame = frame.copy()
    frame.index = pd.DatetimeIndex(frame.index).normalize()
    return frame


def underlying_closes(code: str, start_date: str, end_date: str) -> pd.Series:
    """Daily closes from :func:`underlying_bars`; empty when unavailable."""
    bars = underlying_bars(code, start_date, end_date)
    return bars["close"].astype(float) if not bars.empty else pd.Series(dtype=float)


def sessions_for(closes: pd.Series, start_date: str, end_date: str) -> List[str]:
    """Trading days from the closes, or weekdays when closes are missing."""
    if not closes.empty:
        days = closes.index[(closes.index >= start_date) & (closes.index <= end_date)]
    else:
        days = pd.bdate_range(start_date, end_date)
    return [d.strftime("%Y-%m-%d") for d in days]


def attach_underlying(chain: pd.DataFrame, closes: pd.Series) -> pd.DataFrame:
    """Fill ``underlying_price`` from daily closes; drop it when none match."""
    if chain.empty:
        return chain
    if closes.empty:
        return chain.drop(columns=["underlying_price"])
    chain = chain.copy()
    chain["underlying_price"] = chain["quote_date"].map(closes)
    if chain["underlying_price"].isna().all():
        return chain.drop(columns=["underlying_price"])
    return chain


def fill_expiry_quotes(chain: pd.DataFrame, closes: pd.Series) -> tuple[pd.DataFrame, int]:
    """Settle contracts at intrinsic value on their expiry day when UW has no quote.

    UW's dated chain lists only some expiring contracts on their last day
    (GLD on 2026-11-05: 15 of a few hundred), so trades held to expiry would
    have no exit and silently vanish. Each contract quoted before its expiry
    but missing on the expiry session gets a row there with bid = ask =
    intrinsic value at that day's close, the usual end-of-day settlement.

    Returns:
        The chain with the added rows, and how many were added.
    """
    if chain.empty or closes.empty:
        return chain, 0
    keys = ["underlying_symbol", "option_type", "expiration", "strike"]
    sessions = set(chain["quote_date"].unique())
    before = chain[(chain["quote_date"] < chain["expiration"]) & chain["expiration"].isin(sessions)]
    if before.empty:
        return chain, 0
    contracts = before[keys].drop_duplicates()
    quoted = chain.loc[chain["quote_date"] == chain["expiration"], keys].drop_duplicates()
    missing = contracts.merge(quoted, on=keys, how="left", indicator=True)
    missing = missing[missing["_merge"] == "left_only"].drop(columns="_merge")
    spot = missing["expiration"].map(closes)
    missing = missing[spot.notna()].copy()
    if missing.empty:
        return chain, 0
    spot = spot[spot.notna()]
    is_call = missing["option_type"] == "c"
    intrinsic = (spot - missing["strike"]).where(is_call, missing["strike"] - spot).clip(lower=0.0).round(2)
    itm = intrinsic > 0
    missing["quote_date"] = missing["expiration"]
    missing["bid"] = intrinsic
    missing["ask"] = intrinsic
    missing["delta"] = itm.astype(float).where(is_call, -itm.astype(float))
    missing["underlying_price"] = spot
    for column in ("gamma", "theta", "vega", "volume"):
        missing[column] = 0.0
    for column in ("implied_volatility", "open_interest"):
        missing[column] = float("nan")
    columns = [c for c in chain.columns]
    filled = pd.concat([chain, missing.reindex(columns=columns)], ignore_index=True)
    filled = filled.sort_values(["quote_date", "expiration", "strike", "option_type"], kind="mergesort")
    return filled.reset_index(drop=True), int(len(missing))


def atm_strikes(chain: pd.DataFrame) -> pd.DataFrame:
    """The at-the-money strike for each quote date and expiration.

    ATM is the strike, listed as both a call and a put, nearest the day's
    close (``underlying_price``). Without a close it is the strike where call
    and put mids are closest (put-call parity). Ties go to the lower strike.

    Returns:
        Frame with ``quote_date``, ``expiration``, ``strike``.
    """
    mids = chain.assign(mid=(chain["bid"] + chain["ask"]) / 2.0)
    pairs = mids.pivot_table(
        index=["quote_date", "expiration", "strike"], columns="option_type", values="mid", aggfunc="first"
    )
    if "c" not in pairs.columns or "p" not in pairs.columns:
        return pd.DataFrame(columns=["quote_date", "expiration", "strike"])
    pairs = pairs.dropna(subset=["c", "p"]).reset_index().sort_values(["quote_date", "expiration", "strike"])
    if pairs.empty:
        return pd.DataFrame(columns=["quote_date", "expiration", "strike"])
    parity_gap = (pairs["c"] - pairs["p"]).abs()
    keys = ["quote_date", "expiration"]
    parity_strike = pairs.loc[parity_gap.groupby([pairs[k] for k in keys]).idxmin(), keys + ["strike"]]
    parity_ref = parity_strike.set_index(keys)["strike"]
    ref = pd.Series(float("nan"), index=pairs.index)
    if "underlying_price" in chain.columns:
        spot = chain.groupby("quote_date")["underlying_price"].first()
        ref = pairs["quote_date"].map(spot)
    fallback = pd.Series(list(zip(pairs["quote_date"], pairs["expiration"])), index=pairs.index).map(parity_ref)
    ref = ref.fillna(fallback)
    distance = (pairs["strike"] - ref).abs()
    picked = distance.groupby([pairs[k] for k in keys]).idxmin()
    return pairs.loc[picked, keys + ["strike"]].reset_index(drop=True)


def relabel_deltas(chain: pd.DataFrame, *, atm: bool, min_entry_dte: int) -> pd.DataFrame:
    """Steer Optopsy's delta-based strike choice without dropping any quote.

    Optopsy picks entry strikes by delta, but exits only need the same
    contract's later quote, so rewriting ``delta`` changes which contracts
    can open a trade and nothing else. The UW delta is kept in ``delta_raw``.

    * ``atm``: the ATM strike (:func:`atm_strikes`) of every quote date and
      expiration gets delta +0.50 (call) / -0.50 (put); other strikes get
      +/-0.01, outside :data:`ATM_DELTA_WINDOW`. Both straddle legs then open
      at the same strike, wherever the real deltas sit.
    * ``min_entry_dte``: quotes closer to expiry than this get delta 0, so
      no trade opens on them (they still serve as exits).
    """
    if chain.empty:
        return chain
    chain = chain.copy()
    chain["delta_raw"] = chain["delta"]
    sign = chain["option_type"].map({"c": 1.0, "p": -1.0}).fillna(1.0)
    if atm:
        marks = atm_strikes(chain).assign(_atm=True)
        merged = chain.merge(marks, on=["quote_date", "expiration", "strike"], how="left")
        is_atm = merged["_atm"].eq(True).to_numpy()
        chain["delta"] = sign * 0.01
        chain.loc[is_atm, "delta"] = sign[is_atm] * 0.5
    if min_entry_dte > 0:
        dte = (chain["expiration"] - chain["quote_date"]).dt.days
        chain.loc[dte < min_entry_dte, "delta"] = 0.0
    return chain


# ---------------------------------------------------------------------------
# Artifacts
# ---------------------------------------------------------------------------


def daily_equity(trade_log: pd.DataFrame, sessions: List[str], capital: float) -> pd.Series:
    """Realized equity on every session: capital plus P&L of closed trades."""
    index = pd.DatetimeIndex(pd.to_datetime(sessions)).normalize()
    cumulative = pd.Series(0.0, index=index)
    if not trade_log.empty:
        realized = trade_log.groupby(pd.to_datetime(trade_log["exit_date"]).dt.normalize())["realized_pnl"].sum()
        full = realized.reindex(index.union(realized.index), fill_value=0.0).sort_index().cumsum()
        # An exit on a date outside the session list still counts from then on.
        cumulative = full.reindex(index, method="ffill").fillna(0.0)
    equity = capital + cumulative
    equity.name = "equity"
    return equity


def _describe(strategy: str, row: pd.Series) -> str:
    expiration = pd.Timestamp(row.get("expiration")).strftime("%Y-%m-%d") if pd.notna(row.get("expiration")) else "?"
    detail = str(row.get("description") or "").strip()
    label = f"{strategy} exp {expiration}"
    return f"{label} ({detail})" if detail and detail != "multi-leg" else label


def _num(value: Any, default: float = 0.0) -> float:
    try:
        out = float(value)
    except (TypeError, ValueError):
        return default
    return out if math.isfinite(out) else default


def trade_rows(trade_log: pd.DataFrame, code: str, strategy: str) -> List[Dict[str, Any]]:
    """Entry and exit rows in the fork's ``trades.csv`` layout.

    ``price`` is the net premium per share (positive), ``side`` is ``sell``
    for a credit entry and ``buy`` for a debit entry.
    """
    rows: List[Dict[str, Any]] = []
    for _, trade in trade_log.iterrows():
        entry_cost = _num(trade.get("entry_cost"))
        exit_value = _num(trade.get("exit_proceeds"))
        credit = entry_cost < 0
        qty = _num(trade.get("quantity"), 1.0)
        held = _num(trade.get("days_held"))
        label = f"{code} {_describe(strategy, trade)}"
        rows.append(
            {
                "timestamp": pd.Timestamp(trade["entry_date"]).strftime("%Y-%m-%d"),
                "code": label,
                "side": "sell" if credit else "buy",
                "price": round(abs(entry_cost), 4),
                "qty": qty,
                "reason": "entry",
                "pnl": 0.0,
                "holding_days": 0,
                "holding_bars": 0.0,
                "return_pct": 0.0,
                "event": "entry",
            }
        )
        rows.append(
            {
                "timestamp": pd.Timestamp(trade["exit_date"]).strftime("%Y-%m-%d"),
                "code": label,
                "side": "buy" if credit else "sell",
                "price": round(abs(exit_value), 4),
                "qty": qty,
                "reason": str(trade.get("exit_type") or "exit"),
                "pnl": round(_num(trade.get("realized_pnl")), 2),
                "holding_days": int(held),
                "holding_bars": held,
                "return_pct": round(_num(trade.get("pct_change")) * 100.0, 2),
                "event": "exit",
            }
        )
    return rows


def trade_records(trade_log: pd.DataFrame, code: str) -> List[Any]:
    """Round trips as the fork's ``TradeRecord`` for ``calc_metrics``."""
    from backtest.models import TradeRecord

    records = []
    for _, trade in trade_log.iterrows():
        entry_cost = _num(trade.get("entry_cost"))
        multiplier = _num(trade.get("multiplier"), 100.0)
        qty = _num(trade.get("quantity"), 1.0)
        margin = abs(_num(trade.get("dollar_cost")))
        records.append(
            TradeRecord(
                symbol=code,
                direction=-1 if entry_cost < 0 else 1,
                entry_price=abs(entry_cost),
                exit_price=abs(_num(trade.get("exit_proceeds"))),
                entry_time=pd.Timestamp(trade["entry_date"]),
                exit_time=pd.Timestamp(trade["exit_date"]),
                size=qty * multiplier,
                leverage=1.0,
                pnl=_num(trade.get("realized_pnl")),
                pnl_pct=_num(trade.get("pct_change")),
                exit_reason=str(trade.get("exit_type") or "exit"),
                holding_bars=_num(trade.get("days_held")),
                commission=_num(trade.get("commission")),
                entry_margin=margin,
                exit_margin=abs(_num(trade.get("dollar_proceeds"))),
            )
        )
    return records


def build_metrics(
    equity: pd.Series,
    trade_log: pd.DataFrame,
    code: str,
    capital: float,
    closes: pd.Series,
    summary: Dict[str, Any],
) -> Dict[str, Any]:
    """The fork's metric set, plus Optopsy's options-specific numbers."""
    from backtest.metrics import calc_metrics

    bench_ret = None
    if not closes.empty:
        bench_ret = closes.reindex(equity.index).ffill().pct_change().fillna(0.0)
    metrics = calc_metrics(equity, trade_records(trade_log, code), capital, bars_per_year=252, bench_ret=bench_ret)
    metrics["trade_count"] = int(len(trade_log))
    for key in ("profit_factor", "win_rate", "avg_pnl", "max_win", "max_loss", "var_95", "cvar_95", "total_pnl"):
        if key in summary:
            metrics[f"options_{key}"] = summary[key]
    metrics["equity_basis"] = "realized"
    return metrics


def _write_csv(path: Path, rows: List[Dict[str, Any]], columns: List[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _json_safe(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if hasattr(value, "item"):
        return _json_safe(value.item())
    return value


TRADES_COLUMNS = [
    "timestamp",
    "code",
    "side",
    "price",
    "qty",
    "reason",
    "pnl",
    "holding_days",
    "holding_bars",
    "return_pct",
    "event",
]


def write_artifacts(
    run_path: Path,
    *,
    settings: Dict[str, Any],
    equity: pd.Series,
    trade_log: pd.DataFrame,
    metrics: Dict[str, Any],
    summary: Dict[str, Any],
    closes: pd.Series,
) -> Dict[str, str]:
    """Write the UI artifacts and return their paths."""
    artifacts = run_path / "artifacts"
    artifacts.mkdir(parents=True, exist_ok=True)
    capital = settings["simulate"]["capital"]

    frame = pd.DataFrame({"equity": equity})
    frame["ret"] = frame["equity"].pct_change().fillna(0.0)
    frame["drawdown"] = frame["equity"] / frame["equity"].cummax() - 1.0
    if not closes.empty:
        bench = closes.reindex(frame.index).ffill()
        if bench.notna().any():
            first = bench.dropna().iloc[0]
            frame["benchmark_equity"] = capital * bench / first
            frame["active_ret"] = frame["ret"] - frame["benchmark_equity"].pct_change().fillna(0.0)
    frame.index.name = "timestamp"
    frame = frame.reset_index()
    frame["timestamp"] = frame["timestamp"].dt.strftime("%Y-%m-%d")
    columns = ["timestamp", "ret", "equity", "drawdown"] + [
        c for c in ("benchmark_equity", "active_ret") if c in frame.columns
    ]
    frame[columns].to_csv(artifacts / "equity.csv", index=False)

    _write_csv(artifacts / "trades.csv", trade_rows(trade_log, settings["code"], settings["strategy"]), TRADES_COLUMNS)

    metric_row = {k: (json.dumps(_json_safe(v)) if isinstance(v, (list, dict)) else v) for k, v in metrics.items()}
    _write_csv(artifacts / "metrics.csv", [metric_row], list(metric_row))

    trade_log.to_csv(artifacts / "options_trade_log.csv", index=False)
    (artifacts / "options_summary.json").write_text(
        json.dumps(_json_safe(summary), indent=2, ensure_ascii=False), encoding="utf-8"
    )

    req = run_path / "req.json"
    if not req.exists():
        payload = {
            "prompt": f"Options backtest: {settings['strategy']} on {settings['code']}",
            "context": {
                "codes": [settings["code"]],
                "start_date": settings["start_date"],
                "end_date": settings["end_date"],
            },
        }
        req.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    return {
        name: str(artifacts / name)
        for name in ("equity.csv", "trades.csv", "metrics.csv", "options_trade_log.csv", "options_summary.json")
    }


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def run_options_backtest(
    run_path: Path,
    *,
    progress: Optional[Callable[[str], None]] = None,
    chain_loader: Optional[Callable[..., pd.DataFrame]] = None,
    closes_loader: Optional[Callable[[str, str, str], pd.Series]] = None,
) -> Dict[str, Any]:
    """Load chains, simulate with Optopsy, and write artifacts.

    Args:
        run_path: Run directory holding ``config.json``.
        progress: Receives short status lines.
        chain_loader: Override for :func:`uw_chain.load_chain` (tests).
        closes_loader: Override for :func:`underlying_closes` (tests).

    Returns:
        ``{"settings", "summary", "metrics", "artifacts", "sessions",
        "chain_rows"}``.

    Raises:
        OptionsBacktestError: On a config, data or Optopsy problem.
    """
    op = optopsy_module()
    say = progress or (lambda message: None)

    config_path = run_path / "config.json"
    if not config_path.is_file():
        raise OptionsBacktestError(f"config.json not found in {run_path}")
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise OptionsBacktestError(f"config.json parse error: {exc}") from exc
    settings = parse_config(config)

    strategy_fn = getattr(op, settings["strategy"], None)
    if settings["strategy"] not in strategy_names() or not callable(strategy_fn):
        raise OptionsBacktestError(
            f"unknown Optopsy strategy {settings['strategy']!r}; choose one of: {', '.join(strategy_names())}"
        )

    if closes_loader is None:
        bars = underlying_bars(settings["code"], settings["start_date"], settings["end_date"])
        closes = bars["close"].astype(float) if not bars.empty else pd.Series(dtype=float)
    else:
        bars = pd.DataFrame()
        closes = closes_loader(settings["code"], settings["start_date"], settings["end_date"])
    sessions = sessions_for(closes, settings["start_date"], settings["end_date"])
    if not sessions:
        raise OptionsBacktestError("no trading sessions in the window")
    if len(sessions) > MAX_SESSIONS:
        raise OptionsBacktestError(
            f"window has {len(sessions)} sessions; the limit is {MAX_SESSIONS} (about a year). Split the run."
        )

    say(f"loading {settings['ticker']} option chains for {len(sessions)} sessions (cached days are free)")
    loader = chain_loader or uw_chain.load_chain

    def _tick(done: int, total: int, day: str) -> None:
        if done == total or done % 20 == 0:
            say(f"chains {done}/{total} ({day})")

    try:
        chain = loader(settings["ticker"], sessions, max_dte=settings["max_dte"], progress=_tick)
    except uw_chain.ChainAccessError as exc:
        raise OptionsBacktestError(str(exc)) from exc
    if chain.empty:
        raise OptionsBacktestError("Unusual Whales returned no option quotes for this window")
    chain = attach_underlying(chain, closes)
    chain, expiry_fills = fill_expiry_quotes(chain, closes)
    if expiry_fills:
        say(f"settled {expiry_fills} expiring contracts at intrinsic value (no UW quote on expiry day)")
    chain = relabel_deltas(
        chain, atm=settings["strike_selection"] == "atm", min_entry_dte=settings["min_entry_dte"]
    )

    say(f"simulating {settings['strategy']} on {len(chain)} quotes")
    try:
        result = op.simulate(chain, strategy_fn, **settings["simulate"], **settings["params"])
    except (ValueError, TypeError, KeyError) as exc:
        raise OptionsBacktestError(f"Optopsy rejected the run: {exc}") from exc

    trade_log = result.trade_log.copy()
    summary = dict(result.summary)
    equity = daily_equity(trade_log, sessions, settings["simulate"]["capital"])
    metrics = build_metrics(equity, trade_log, settings["code"], settings["simulate"]["capital"], closes, summary)
    artifacts = write_artifacts(
        run_path,
        settings=settings,
        equity=equity,
        trade_log=trade_log,
        metrics=metrics,
        summary=summary,
        closes=closes,
    )
    if not bars.empty:
        # The run page's price chart reads artifacts/ohlcv_<code>.csv.
        ohlcv_path = run_path / "artifacts" / f"ohlcv_{settings['code']}.csv"
        columns = [c for c in ("open", "high", "low", "close", "volume") if c in bars.columns]
        bars[columns].rename_axis("trade_date").to_csv(ohlcv_path, date_format="%Y-%m-%d")
        artifacts[ohlcv_path.name] = str(ohlcv_path)
    return {
        "settings": settings,
        "summary": summary,
        "metrics": metrics,
        "artifacts": artifacts,
        "sessions": len(sessions),
        "chain_rows": int(len(chain)),
        "expiry_fills": expiry_fills,
        "strike_selection": settings["strike_selection"],
    }
