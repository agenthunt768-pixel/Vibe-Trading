---
name: UW Options Opportunity Scan
description: Post-close Unusual Whales options-flow scan. Confirms the previous run's flags with open interest, then lists the top new flow setups, hedges and earnings risks.
markets: [us]
suggested_schedule: "0 6 * * 2-6"
suggested_timezone: Asia/Singapore
data_capabilities:
  - Unusual Whales option contract screener rows for the last completed US session, filtered by side, premium, days to expiry and volume against open interest
  - Unusual Whales stock screener rows with next earnings date, IV rank and issue type
  - Unusual Whales open interest changes per ticker and per contract
  - Unusual Whales GEX levels per ticker (gamma flip, call wall, put wall)
  - Reading and writing one small JSON state file between runs
variables:
  min_premium: "250000"
  top_n: "5"
  state_file: "~/.vibe-trading/uploads/uw-scan/flags.json"
---

# UW options opportunity scan

Find the strongest new options-flow setups in US single stocks from the last
completed session, and check whether the previous run's setups were confirmed.

Resolve the current date and time from the run environment on every run. This
instruction text is stored once and replayed on every fire, so it contains no
date of its own. Unusual Whales data is a snapshot of the last completed US
session: confirm the session date from the returned rows and print it in the
first line.

## Inputs

- Minimum premium per contract: {{min_premium}} USD
- Number of setups to report: {{top_n}}
- State file: `{{state_file}}`

## Tools

Use the Unusual Whales MCP tools (`mcp_unusualwhales_*`; call `load_tools`
with the exact names first). Do not use web search for any figure.

- `get_options_screener`: contract scans.
- `get_stock_screener`: next earnings date, IV rank, issue type (pass `ticker`).
- `get_open_interest_changes`: open interest change per ticker and contract.
- `get_gex_levels`: gamma flip, call wall and put wall per ticker.
- `read_file` and `write_file`: the state file. Scheduled runs have no shell,
  so do not use `bash`; parse large saved results with `read_file`.

Keep every list call to `limit` 15 and request only the fields you use, so each
result fits in one piece. Call per-ticker tools only for the final shortlist.

## Steps

1. **Load the state file.** Read `{{state_file}}` with `read_file`. If it
   does not exist, this is the first run: say so in one line and skip step 2.
2. **Confirm the previous run.** For each contract in the most recent run in
   the file, call `get_open_interest_changes` for its ticker and find that
   contract. Mark it:
   - `CONFIRMED` when open interest rose by at least half of the volume
     recorded for it (the trade was opened and is still held);
   - `DROPPED` when open interest was flat or fell;
   - `UNKNOWN` when the contract is not in the result. Say why.
   Open interest for a session is published the next morning US time, so only
   contracts from a session before the one in this run's data can be checked.
   Leave newer ones for the next run.
3. **Scan.** Call `get_options_screener` three times for the last completed
   session. Every call: stocks only (no ETFs or indices), `min_dte` 7,
   `min_premium` {{min_premium}}, volume above open interest, `limit` 15.
   - Bullish: calls, mostly ask side.
   - Bearish: puts, mostly ask side.
   - Put selling: puts, mostly bid side.
   Keep only ticker, contract (option symbol), type, strike, expiry, DTE,
   stock price, OTM %, premium, volume, open interest, ask/bid side %, delta,
   IV. If a filter name is rejected, read one row first and use the real field
   names. Never invent a field.
4. **Sort out what is not a fresh directional trade.**
   - `|delta| < 0.10`: far out-of-the-money tail hedge. List under Hedges.
   - Bid-side puts more than 5% in the money: usually closing or rolling, not
     new put selling. List under Hedges / closing.
   - Earnings within 14 days: event positioning. List under Earnings flags.
   - ETFs and indices: drop. Check issue type with `get_stock_screener` when
     unsure.
5. **Check the shortlist.** For tickers left with two or more contracts in the
   same direction, or over 1,000,000 USD premium, call `get_stock_screener`
   (`ticker`) for next earnings date and IV rank, then `get_gex_levels` for
   the gamma flip, call wall and put wall. At most {{top_n}} tickers, plus any
   needed for step 2.
6. **Rank** the remaining setups by, in order: several strikes or expiries in
   the same direction; ask-side share above 90% (bid-side for put selling);
   volume against open interest; IV rank below 40; no earnings before expiry.
   Premium size only breaks ties.
7. **Save state.** Write the top {{top_n}} back to `{{state_file}}` with
   `write_file` (it creates the folder). Keep the last 10 runs, newest last,
   as JSON: `{"runs": [{"run_at": ..., "session_date": ..., "flags":
   [{"ticker", "contract", "direction", "premium", "volume",
   "open_interest", "ask_pct", "bid_pct"}]}]}`. Write valid JSON only.

## When data is missing

A source that returns nothing, errors out, or is not configured is a fact to
report, not a gap to fill.

- Name every missing item explicitly in a `Data gaps` section, with the reason
  when the failure gave one.
- Continue using only the evidence actually retrieved.
- Never substitute a value from memory, from a general prior, from a
  third-party summary, or from an earlier run of this playbook. The state
  file is only used to know which contracts to re-check; every number in the
  report comes from this run's calls.
- Never present a stale figure as current. Print the session date the data
  covers.
- If a whole section has no evidence, keep its heading and write
  `no data retrieved` under it.

## Output

Plain markdown that reads well in a chat app (no wide tables), in this order:

1. One line: session date covered, and "flow observations, not
   recommendations".
2. `Confirmed from last run`: one line per contract with its mark and the
   open interest change.
3. `Top setups`: up to {{top_n}} numbered entries, each three short lines:
   ticker, contract, direction and premium; why (side %, volume/OI, strikes,
   IV rank); risk and invalidation level with its source (GEX flip, call
   wall or put wall).
4. `Hedges / closing`: one line each.
5. `Earnings flags`: one line each.
6. `Data gaps`.
7. `## Verdict`: the machine-readable tail, and the only section nothing may
   follow. One line per ticker in Top setups or Confirmed:
   `- TICKER: STATE - one short reason`, with STATE one of `BULLISH`,
   `BEARISH`, `CONFIRMED`, `DROPPED`. When nothing qualified, write the
   heading with no lines under it. This section reports flow state, not
   advice: the Boundaries below still apply.

Keep the whole report under roughly 450 words.

## Boundaries

- This is a factual flow briefing. No buy, sell, or hold calls, no price
  targets, no position sizing, no leverage suggestions. Invalidation levels
  are where the flow read stops holding, not trade instructions.
- Do not place, modify, or cancel any order, and do not touch a live trading
  connector.
- Use only read-only Unusual Whales tools. Do not change watchlists, alerts or
  any Unusual Whales account setting.
- Write no file other than `{{state_file}}`.
