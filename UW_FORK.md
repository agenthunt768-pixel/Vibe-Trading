# Unusual Whales fork of Vibe-Trading

This fork of [HKUDS/Vibe-Trading](https://github.com/HKUDS/Vibe-Trading) adds
[Unusual Whales](https://unusualwhales.com/public-api/mcp) (UW) as the market
data source for US stocks, ETFs and options.

## Branches

| Branch | Purpose |
| --- | --- |
| `main` | Clean mirror of upstream `main`. Never commit here. |
| `uw-integration` | Our changes, on top of upstream `cee7299` (Nov 26, 2026). Run and develop from here. |

## What we change

Keep the diff small so upstream merges stay clean:

1. **Agent tools (no code):** the official UW MCP is added to
   `~/.vibe-trading/agent.json` under `mcp_servers.unusualwhales`
   (`streamableHttp`, `https://api.unusualwhales.com/api/mcp`, header
   `Authorization: Bearer <UW_API_KEY>`). `enabled_tools` limits the agent to
   read-only market tools: no watchlist/dashboard writes and no `get_my_*`
   personal-account reads. The agent sees them as `mcp_unusualwhales_<tool>`.
2. **Backtest and price data:** one new file,
   `agent/backtest/loaders/unusualwhales_loader.py`, using UW's REST candles
   (`/api/stock/{ticker}/ohlc/{1d|5m|...}`). Daily history goes back to about
   2010 and is split-adjusted. Intraday is fetched one day per call, regular
   session only, up to 120 trading days.
3. **Registration and routing:** lines marked `# Unusual Whales fork` in
   `agent/backtest/loaders/registry.py` (source list, import list, appended to
   the `us_equity` chain, price caliber `split`), `agent/backtest/metrics.py`
   (annualisation, same as Yahoo) and `agent/src/market_data.py` (`.US` symbols
   start from the head of the `us_equity` chain). Upstream's default order is
   unchanged; to use UW first, set in `agent/.env`:

   ```
   MARKET_DATA_ORDER_US_EQUITY=unusualwhales,yahoo,stooq,sina,eastmoney,yfinance,tiingo,fmp,finnhub,alphavantage,longbridge,akshare,local
   ```

   The value must list every source in the chain exactly once. Without
   `UW_API_KEY` the loader reports itself unavailable and the chain moves on.

   A backtest can also ask for UW by name: `"source": "unusualwhales"` in the
   run's `config.json` (US equities only, needs `UW_API_KEY`, daily bars
   split-adjusted but not dividend-adjusted, so returns run slightly below
   Yahoo's). `"source": "auto"` follows the chain above. The source is listed
   in the MCP `backtest` and `get_market_data` tool descriptions and in the
   `data-routing` skill's Source Overview table, so MCP clients and the agent
   both see it.
4. **Wide UW results:** `agent/src/tools/uw_result_trim.py`, hooked into
   `agent/src/tools/mcp.py`. Rows wider than 30 fields (for example
   `get_stock_screener`, about 100 fields) are cut to core columns plus the
   columns the call filtered or ordered on. UW tools get an optional local
   `fields` argument for extra columns. When `data` is present, the duplicate
   `structured_content`/`content`/`text` copies are dropped, so each result is
   carried once. UW tools (`mcp_unusualwhales_*`) also skip the per-ticker
   identity lock (marked lines in `agent/src/agent/instrument_identity.py`),
   because UW is US-only and its list tools span many tickers.
5. **Agent skill:** `agent/src/skills/unusual-whales/SKILL.md` tells the agent
   when to use UW tools (screens, flow, delta, open interest, the S&P 500 list
   via `get_stock_screener is_sp500=true`) and how to read buying vs selling.
   Without it the agent ignores UW unless the prompt names it. It also says
   to parse big saved results once with bash, find backtest files with
   `list_backtest_runs`/`read_run_artifact` instead of guessing paths, and
   `describe` a quantlib function before calling it. The Mac installs the
   `stats` extra (statsmodels, arch) for quantlib's time-series tests.
6. **US focus:** `agent/src/agent/uw_skill_filter.py`, hooked into
   `agent/src/agent/skills.py` on marked lines, hides 14 China-market skills
   (tushare, akshare, eastmoney, A-share and HK flow, Chinese bonds and so on).
   The files stay on disk so upstream merges don't conflict. Set
   `VIBE_TRADING_HIDDEN_SKILLS=none` to show them again, or a comma list to
   choose your own. Tests run with every skill shown.
7. **Welcome-screen prompts:** `frontend/src/components/chat/UwExamples.tsx`
   (one marked line in `WelcomeScreen.tsx`) shows clickable UW prompt cards,
   each naming the UW tool to use. English only, kept out of the locale files.
   Rebuild the frontend (`cd frontend && npm run build`) after pulling.
8. **Scheduled UW playbook:** `agent/src/scheduled_research/uw_playbooks/uw-opportunity-scan.md`,
   searched after upstream's bundled playbooks (marked lines in
   `agent/src/scheduled_research/playbooks.py`; `VIBE_TRADING_UW_PLAYBOOKS=0`
   hides it). It scans the options contract screener for ask-side calls,
   ask-side puts and bid-side puts, moves tail hedges, deep in-the-money
   bid-side puts and pre-earnings flow out of the top list, ranks the rest,
   checks GEX levels, and confirms the previous run's flags with open
   interest changes. Flags persist between runs in
   `~/.vibe-trading/uploads/uw-scan/flags.json` through `read_file` and
   `write_file`: scheduled runs get no shell, and that folder is in both
   tools' allowed roots and in the `vibe-home` Docker volume. Suggested
   schedule: 06:00 Asia/Singapore, Tuesday to Saturday (after each US
   session). It only runs when the scheduler is on
   (`VIBE_TRADING_ENABLE_SCHEDULER=1` in `agent/.env`); create the job on the
   Scheduled page or with
   `POST /scheduled-runs/playbooks/uw-opportunity-scan` (body `{}` uses the
   suggested schedule). Results stay in the app unless the job has a delivery
   channel (Telegram, email, Slack and so on). Tested in
   `agent/tests/test_uw_playbooks.py`; `tests/conftest.py` hides it from
   upstream's catalogue tests.
9. **Tests:** `agent/tests/test_unusualwhales_loader.py` and
   `agent/tests/test_uw_result_trim.py` (all HTTP mocked), `agent/tests/test_uw_skill_filter.py`, one marked line each
   in `tests/test_loader_contract.py` and `tests/test_registry.py`, and a marked
   block in `tests/conftest.py` that skips upstream's README source and skill
   count checks (the fork doesn't rewrite the seven translated READMEs).
9. **Options backtests (optional Optopsy add-on):** a new `options_backtest`
   tool (MCP and agent) runs end-of-day options strategies with
   [Optopsy](https://github.com/goldspanlabs/optopsy) on UW option chains.
   * `agent/backtest/options/uw_chain.py` pulls a past session's full chain
     from `/api/stock/{ticker}/option-contracts?date=` (NBBO bid/ask, delta,
     greeks, IV, volume, OI; about 14 pages a day for GLD) and caches each day
     under `~/.vibe-trading/cache/uw_option_chains/`. How far back it reaches
     depends on the UW plan (ours: 2024-01-04).
   * `agent/backtest/options/runner.py` reads `config.json` (underlying,
     dates, Optopsy strategy name and params, capital), runs `optopsy.simulate`
     and writes `artifacts/equity.csv`, `trades.csv` and `metrics.csv` in the
     same layout as `backtest`, so the web UI lists and charts the run. Equity
     is realized P&L only. End-of-day only: no intraday or 0DTE timing.
     Straddles default to `strike_selection: "atm"` (both legs at the strike
     nearest the close; the runner relabels deltas so Optopsy picks it), and
     expiring contracts UW omits on expiry day settle at intrinsic value.
     UW pages start at 0; the cache file name carries a version (`v2`).
   * `agent/src/tools/options_backtest_tool.py` (agent tool) and the
     `options_backtest` block in `agent/mcp_server.py`.
   * **Licensing:** Optopsy is AGPL-3.0, so it is never vendored and never a
     required dependency; this fork's code stays MIT. Install it with
     `scripts/install_options_addon.sh` (Python 3.12/3.13; installs with
     `--no-deps` because Optopsy caps `rich<15`, which only its data CLI
     uses). The `options` extra in `pyproject.toml` is the plain-pip route.
     Without Optopsy the tool stays listed and returns these steps.
   * **Docker:** the image moved from Python 3.11 to 3.12 for Optopsy (the
     hash lock installs unchanged) and installs the add-on by default; build
     with `--build-arg WITH_OPTIONS=0` to leave it out.
   * Tests: `agent/tests/test_options_backtest.py` (synthetic chains, no
     network). The fork's conftest also skips upstream's README MCP/agent tool
     count checks, and `options_backtest` is on the known mutating MCP tools
     list in `tests/test_mcp_new_tools.py`.

10. **Sector dashboard (in progress):** a "Dashboard" entry under Everyday
   research opens `frontend/src/pages/Dashboard.tsx` at `/dashboard`: one card
   per sector (11 UW sectors) with a fields-only description and a small
   unusual-activity table, from made-up demo data for now
   (`frontend/src/components/dashboard/`: `types.ts`, `summary.ts`,
   `demoData.ts`, `SectorCard.tsx`, `SectorDetailDialog.tsx` (expand icon opens
   a popup with stats, per-ticker breakdown, all trades and news), `news.ts`
   (company-news source allowlist for UW `/api/news/headlines`; drops
   price-prediction posts, never shows sentiment), `rules.ts` (tags each
   trade: OTM, Vol > OI, Sweep, Block, Repeat, Short-dated, IV jump, Event,
   OI kept; thresholds in `RULES`; a page filter shows rows matching every
   selected tag), `NewsLinksPanel.tsx` (below the banner: company news
   grouped by theme across sectors next to the flagged trades in the same
   tickers; `newsLinks.ts` builds it from the live snapshot with keyword
   themes and the tag rules, no model call; a close button hides it and the
   choice is kept in localStorage), `tickerNotes.ts` (note under each card's
   table for tickers with 2+ trades: count, premium, call/put strikes, sides,
   expiries, repeated contracts), `liveApi.ts` and
   `RefreshSteps.tsx` (Refresh button with a live step list). Backend:
   `agent/src/uw_dashboard/` (`refresh.py` pulls sector ETFs, the 50 most
   active stocks per sector, their session flow alerts, and company headlines
   for the 5 biggest-premium tickers on each card (last 14 days) on demand,
   up to about 80 UW REST calls, and saves the last good snapshot to
   `~/.vibe-trading/uploads/dashboard/snapshot.json`; `routes.py` serves
   `/api/uw-dashboard/snapshot` and `/api/uw-dashboard/refresh`, registered on
   marked lines in `agent/api_server.py`; nothing is scheduled; test
   `agent/tests/test_uw_dashboard_refresh.py`); test
   `src/pages/__tests__/Dashboard.test.tsx`). Marked lines in
   `frontend/src/components/layout/navigation.ts`, `frontend/src/router.tsx`,
   `frontend/src/i18n/index.ts` and `frontend/src/i18next.d.ts`. Its English
   labels live in `frontend/src/i18n/uwFork.ts`, merged into the English
   resources at startup, so the 11 locale JSON files stay untouched (other
   languages fall back to English). Upstream's `Navigation.test.tsx` expects
   the extra link.
11. **Skew scanner (in progress):** "Skew scanner" below Dashboard opens
   `frontend/src/pages/SkewScanner.tsx` (`/skew-scanner`). Rows per ticker:
   25-delta and 10-delta risk-reversal skew (UW
   `/api/stock/{t}/historical-risk-reversal-skew`, `delta` must be 10 or 25,
   history only spans one expiry's listed life, so use monthly expiries),
   its 1-year percentile and 1d/1w z-scores, plus IV rank, VRP and 180/30
   steepness from the stock screener. `frontend/src/components/skew/rules.ts`
   flags rare setups (1-year extremes, shocks, calls over puts, price/skew
   split, wing bid, cheap vol at extreme, earnings before expiry, inverted
   term) with a factual note per row. Demo data only so far
   (`components/skew/demoData.ts`); test `src/pages/__tests__/SkewScanner.test.tsx`.
   Same marked-line pattern as the dashboard for navigation, router and strings.

When merging upstream, conflicts can only be on the marked lines.

Secrets live only in `agent/.env` (`UW_API_KEY`). Never commit `.env` files.
`.gitignore` ignores every `.env*` file (except `.env.example`), and
`.githooks/pre-commit` refuses to commit one even with `git add -f`. Enable the
hook once per clone:

```bash
git config core.hooksPath .githooks
```

## Sync with upstream

`uw-integration` is held at upstream `cee7299` because the Nov 27-30 upstream
chat rewrite misaligns tool calls in the UI. Check that UI before merging a
newer `main` into it.

```bash
git fetch upstream
git checkout main && git merge --ff-only upstream/main && git push origin main
git checkout uw-integration && git merge main && git push origin uw-integration
```

Or press **Sync fork** on GitHub for `main`, then merge `main` into
`uw-integration`.
