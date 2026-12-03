"""Options backtest tool: Optopsy simulation on Unusual Whales end-of-day chains.

[Unusual Whales fork] Optopsy is an optional add-on (AGPL-3.0, installed
separately); without it the tool stays listed and answers with the install
steps instead of failing obscurely. See ``backtest/options/runner.py`` for the
``config.json`` layout and the artifacts written.
"""

from __future__ import annotations

import json
from typing import Any

from src.agent.progress import emit_progress
from src.agent.tools import BaseTool
from src.tools.path_utils import safe_run_dir

DESCRIPTION = (
    "Backtest an options strategy (end-of-day) with the Optopsy add-on on Unusual Whales "
    "option chains (US underlyings, needs UW_API_KEY; history from about 2024-01). "
    "run_dir must hold config.json: {\"underlying\": \"GLD.US\", \"start_date\": \"YYYY-MM-DD\", "
    "\"end_date\": \"YYYY-MM-DD\", \"strategy\": <Optopsy strategy such as short_puts, "
    "short_strangles, iron_condor, long_straddles, short_put_spread, covered_call, "
    "long_call_calendar>, \"params\": {\"max_entry_dte\": 30, \"exit_dte\": 7, "
    "\"leg1_delta\": {\"target\": 0.3, \"min\": 0.2, \"max\": 0.4}, \"stop_loss\": -1.0, "
    "\"take_profit\": 0.5, ...}, \"capital\": 100000, \"quantity\": 1, \"max_positions\": 1, "
    "\"commission_per_contract\": 0.65}. Writes artifacts/equity.csv, trades.csv and "
    "metrics.csv (the web UI charts them). Equity is realized P&L only. One run covers at "
    "most ~1 year; chains are cached, so reruns are fast. End-of-day only: no intraday or "
    "same-day (0DTE) entries and exits. Straddles (long_/short_straddles) open both legs "
    "at the strike nearest the close by default (\"strike_selection\": \"atm\"; set "
    "\"delta\" to use leg deltas). \"min_entry_dte\" (default 1 when exit_dte is 0) stops "
    "entries on the expiry day. Expiring contracts UW does not quote on expiry day settle "
    "at intrinsic value."
)


def run_options_backtest_tool(run_dir: str) -> str:
    """Validate ``run_dir`` and run the options backtest; returns JSON."""
    from backtest.options import runner

    try:
        run_path = safe_run_dir(run_dir)
    except ValueError as exc:
        return json.dumps({"status": "error", "error": str(exc)}, ensure_ascii=False)

    if not runner.optopsy_available():
        return json.dumps(
            {"status": "error", "error": runner.OPTOPSY_INSTALL_HINT, "run_dir": run_dir},
            ensure_ascii=False,
        )

    from src.core.state import RunStateStore

    def _progress(message: str) -> None:
        emit_progress("simulate", message=message)

    emit_progress("validate", message="reading config.json")
    try:
        result = runner.run_options_backtest(run_path, progress=_progress)
    except runner.OptionsBacktestError as exc:
        if (run_path / "config.json").is_file():
            RunStateStore().mark_failure(run_path, str(exc))
        return json.dumps({"status": "error", "error": str(exc), "run_dir": run_dir}, ensure_ascii=False)
    except Exception as exc:  # noqa: BLE001 - report, never crash the agent loop
        RunStateStore().mark_failure(run_path, f"{type(exc).__name__}: {exc}")
        return json.dumps(
            {"status": "error", "error": f"{type(exc).__name__}: {exc}", "run_dir": run_dir},
            ensure_ascii=False,
        )

    RunStateStore().mark_success(run_path)
    metrics = result["metrics"]
    keep = (
        "final_value",
        "total_return",
        "annual_return",
        "max_drawdown",
        "sharpe",
        "sortino",
        "win_rate",
        "profit_factor",
        "trade_count",
        "avg_holding_days",
        "benchmark_return",
        "options_avg_pnl",
        "options_max_loss",
        "options_cvar_95",
    )
    envelope: dict[str, Any] = {
        "status": "ok",
        "run_dir": run_dir,
        "underlying": result["settings"]["code"],
        "strategy": result["settings"]["strategy"],
        "window": [result["settings"]["start_date"], result["settings"]["end_date"]],
        "sessions": result["sessions"],
        "chain_rows": result["chain_rows"],
        "strike_selection": result.get("strike_selection"),
        "expiry_settled_at_intrinsic": result.get("expiry_fills", 0),
        "metrics": {k: metrics.get(k) for k in keep if k in metrics},
        "equity_basis": "realized P&L only; open positions are not marked to market",
        "artifacts": result["artifacts"],
    }
    return json.dumps(envelope, ensure_ascii=False, default=str)


class OptionsBacktestTool(BaseTool):
    """Optopsy options backtest on Unusual Whales chains."""

    name = "options_backtest"
    description = DESCRIPTION
    parameters = {
        "type": "object",
        "properties": {
            "run_dir": {"type": "string", "description": "Run directory holding config.json"},
        },
        "required": ["run_dir"],
    }
    repeatable = True
    is_readonly = False

    def execute(self, **kwargs: Any) -> str:
        """Run the options backtest."""
        return run_options_backtest_tool(kwargs["run_dir"])
