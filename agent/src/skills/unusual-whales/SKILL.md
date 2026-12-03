---
name: unusual-whales
category: data-source
description: "Unusual Whales (UW) tools for US stocks, ETFs and options: options flow and volume, directional delta, ask/bid-side buying vs selling, Greeks/GEX, IV, open interest, dark pool, earnings, and US index membership (S&P 500 list via the screener). Use for any US options-flow, screening or universe question."
---

# Unusual Whales (UW)

UW is this install's paid US market data source. Prefer it over web search and
free sources for US stocks, ETFs and options. It does not cover non-US markets.

## Two ways UW is wired in

1. **Price bars for backtests and `get_market_data`:** the `unusualwhales`
   loader (daily back to about 2010, split-adjusted; intraday up to 120 days).
   This is automatic for `.US` symbols. Do not refetch prices through MCP.
2. **Everything else:** MCP tools named `mcp_unusualwhales_<tool>`. They are in
   the tool catalog but deferred: call `load_tools` with the exact names before
   using them. Only read-only tools are enabled.

## Which tool for which question

| Need | Tool (`mcp_unusualwhales_` + ...) |
| --- | --- |
| Screen stocks on options volume, delta, IV, market cap, sector | `get_stock_screener` |
| **S&P 500 constituents / US index universe** | `get_stock_screener` with `is_sp500=true`, `limit=50`, `offset` = page number (0, 1, 2...) until empty |
| Screen option contracts | `get_options_screener` |
| One ticker's daily options volume, call/put split, ask/bid side, delta (up to 2 years) | `get_ticker_ohlc_latest_or_date` |
| Flow alerts / unusual trades | `get_flow_alerts`, `get_option_trades` |
| Flow by expiry, Greek flow (delta/vega flow) | `get_flow_per_expiry`, `get_greek_flow_by_ticker` |
| Open interest building or unwinding | `get_open_interest_changes` |
| Option chains | `get_options_chain`, `get_chains_for_expiry`, `get_historic_chains` |
| Dark pool | `get_dark_pool_trades` |
| Earnings dates and history | `get_earnings_history` (the screener also has next earnings date) |
| Company, financials, analysts, insiders, congress, institutions, short data | `get_company_info`, `get_stock_financials`, `get_analyst_ratings`, `get_insider_transactions`, `get_congress_trades`, `get_institution_holdings`, `get_short_data_by_ticker` |
| Multi-leg trades (spreads, condors, straddles, calendars) | `get_multi_trades` |
| Gamma/GEX levels, call/put walls, vanna, charm, dealer positioning | `get_gex_levels`, `get_greek_exposure_by_ticker`, `get_greek_flow_by_ticker` |
| Lit vs dark volume | `get_ticker_lit_flow`, `get_dark_pool_trades` |
| Market-wide and sector options sentiment | `get_market_tide`, `get_market_sector_tide` |
| Upcoming earnings, expected moves | `get_upcoming_earnings` |
| Congress trades | `get_recent_congress_trades` |
| Correlations, relative performance | `get_correlations`, `get_ticker_performances` |
| Resolve an ambiguous company name to a ticker | `search_symbol` (UW tools do not need it for plain US tickers) |

If a tool name here is not in the catalog, search the catalog for
`mcp_unusualwhales_` and pick the closest name. Never invent field names: read
one row first, or the result's `uw_trim.available_fields` list.

## Common questions and the tools that answer them

These follow Unusual Whales' own Mr. Whale prompt library.

- Biggest put/call buys today by premium, excluding ETFs: `get_flow_alerts` (ask side, sort by premium, exclude ETFs/indices).
- Short-dated call flow with high premium at the ask; opening trades under 14 DTE: `get_flow_alerts` with expiry and side filters.
- Premium large relative to open interest; volume above OI: `get_flow_alerts` or `get_options_screener`.
- Open interest up 50%+ or rising 3+ days in a row: `get_open_interest_changes`.
- Dealer positioning (GEX, delta, vanna, charm) for SPY/QQQ: `get_gex_levels` plus `get_greek_exposure_by_ticker`.
- Dark-pool prints in names with bullish flow: `get_dark_pool_trades` crossed with `get_flow_alerts`.
- Strong performers with unusual put selling (puts at the bid): `get_stock_screener` plus `get_ticker_performances`.
- Earnings this week with unusual options activity, largest expected moves: `get_upcoming_earnings` plus the screener's volume fields.
- Insider or Congress buys in names with bullish flow: `get_insider_transactions` or `get_recent_congress_trades`, crossed with flow.
- Is flow confirming or fading the price move (e.g. SPY): `get_ticker_ohlc_latest_or_date` (volume and ask/bid by day) against the close.

Not available here: anything about "my" journal, watchlists, dashboards or
notifications. Those UW tools are personal or write tools and are switched
off; say so instead of guessing.

## Keep calls few

- List tools (flow alerts, insider trades, Congress trades, dark pool,
  screeners, earnings) answer many tickers at once. Call each **once** with
  broad filters (date range, market cap, limit 50-100) and filter the rows
  yourself. Do not loop one ticker at a time.
- Only call per-ticker tools (`get_ticker_ohlc_latest_or_date`, Greek and GEX
  tools) for the final shortlist, usually 5 names or fewer.
- Ask for the columns you need with `fields=[...]` and keep `limit` small, so
  a result fits in one piece instead of being split into parts.

## Large results, backtest files and quantlib

- **Big UW results** (GEX by strike, greek exposure, option chains, candles)
  are saved to `_result_file` when they are too large for one reply. Parse
  that JSON file **once** with `bash` (e.g. a short python script that loads
  it, filters the strikes or dates you need and prints a small table). Do not
  page through `parts/1.txt`, `parts/2.txt`... with `read_file`.
- **Backtest outputs:** never guess file paths such as `trades.csv`,
  `metrics.json` or `code/signal_engine.py`. Call `list_backtest_runs` to get
  the `run_dir`, then `read_run_artifact(run_dir=..., artifact="metrics" |
  "trades" | "equity" | "run_card")`. Use `artifact="run_card"` or
  `format="meta"` first to see what exists.
- **quantlib_call:** before the first `call` to a function, run
  `action="describe"` with the module and function to get the exact
  argument names, then call with those names. Do not guess keyword names.
  If a function says a package is missing (e.g. statsmodels for
  `granger_test`), say so and use another method instead of retrying.

## Reading the screener correctly

- `dir_delta` is **cumulative** directional delta (returned as `cum_dir_delta`).
  There is no separate same-day delta field.
- Rows have about 100 fields and are trimmed to core columns plus the columns
  your filters and ordering reference. Pass `fields=[...]` to keep others.
- The latest complete snapshot is the previous session. Rows for today show
  zero volume until the session finishes.
- Keep `limit` around 10-25 so a result fits in one piece.
- Strict volume ladders (today > 3-day > 7-day > 30-day average) often match
  nothing. `today > 7-day avg > 30-day avg` is usually enough.

## Interpreting flow

- **Buying vs selling:** volume at the ask is mostly buying, at the bid mostly
  selling. Raw volume alone does not show direction.
- **Bullish:** calls bought at the ask (call ask > call bid), positive delta.
- **Bearish** comes in two forms: puts bought at the ask (put ask > put bid),
  or calls sold at the bid (call bid > call ask). Both push delta negative.
  Call selling alone is often covered calls by holders: read it as "no rally
  expected" rather than "expecting a fall". Puts bought and calls sold together
  is the strongest bearish read.
- **ETFs:** index and sector ETF puts are mostly portfolio hedges. Exclude ETFs
  from single-name screens unless the question is about the ETF.
- **Earnings:** heavy flow in the two weeks before earnings is often event
  positioning or hedging. Flag it.
- **One-day spikes** (for example 30x normal call volume on one day) are usually
  a single large trade. Confirm a trend day by day over about 10 sessions.

## Factor and backtest work on US stocks

- Build the universe from the screener (`is_sp500=true`, `offset` is a page number) instead of scraping
  the web for index lists.
- Prices come from the `unusualwhales` loader automatically.
- Options-flow factors (option volume vs its 30-day average, ask-side share,
  delta, IV rank) need daily history per ticker from
  `get_ticker_ohlc_latest_or_date` (up to 2 years). That is one call per ticker,
  so keep the universe small or say how long it will take.
- The UW REST limit is about 120 requests a minute; the loader paces itself.

## Options strategy backtests

- To backtest an options strategy (puts, strangles, spreads, condors,
  calendars...), write `config.json` in a run directory and call
  `options_backtest`, not `backtest`: it simulates with the Optopsy add-on on
  UW end-of-day chains and saves equity, trades and metrics the web UI shows.
  Do not hand-write a pricing script for this.
- Pick `params` from the tool description (`max_entry_dte`, `exit_dte`,
  per-leg `leg1_delta`..., `stop_loss`, `take_profit`, `max_hold_days`).
  Straddles open at the strike nearest the close automatically (ATM mode);
  for 1-2 DTE straddles held to expiry use `max_entry_dte: 2, exit_dte: 0`.
- Chains cost about 14 calls per day uncached (about 7 seconds), so a year
  takes roughly half an hour the first time. Say so, or start with a month.
- History starts 2024-01-04 on this plan. End-of-day only: no intraday or
  same-day (0DTE) timing; say so when asked for it.
- If the tool says Optopsy is not installed, pass the install steps on.
