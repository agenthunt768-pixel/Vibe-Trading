---
name: UW Options Opportunity Scan
description: Post-close Unusual Whales options-flow scan. Confirms the previous run's flags with open interest, then lists the top new flow setups, spreads/rolls, hedges and earnings risks.
markets: [us]
suggested_schedule: "0 6 * * 2-6"
suggested_timezone: Asia/Singapore
data_capabilities:
  - Unusual Whales option contract screener rows for the last completed US session, filtered by side, premium, days to expiry and volume against open interest
  - Unusual Whales stock screener rows with 30-day average call and put volume, net premium, cumulative directional delta, IV rank and next earnings date
  - Unusual Whales open interest changes per ticker and per contract
  - Unusual Whales GEX levels per ticker (gamma flip, call wall, put wall)
  - Reading and writing small JSON files between steps and between runs
variables:
  min_premium: "250000"
  top_n: "5"
  scan_dir: "~/.vibe-trading/uploads/uw-scan"
---

# UW options opportunity scan

Resolve the current date and time from the run environment on every run. This
text is stored once and replayed, so it has no date of its own. Unusual Whales
data is a snapshot of the last completed US session; take that date from the
first tool result and use it everywhere as SESSION.

## Rules

- First call `load_tools` with these exact names (full prefix, nothing else):
  `mcp_unusualwhales_get_market_state`, `mcp_unusualwhales_get_options_screener`,
  `mcp_unusualwhales_get_stock_screener`, `mcp_unusualwhales_get_gex_levels`,
  `mcp_unusualwhales_get_open_interest_changes`.
- **Always pass `fields`.** Without it these tools return only 4 or 5 columns.
  Field names that do not exist are dropped silently, so use exactly the names
  listed below and never invent one.
- **Each call at most once.** The call budget is in each step. After a step,
  write its result with `write_file` to the step file named there, using the
  full path starting `{{scan_dir}}/`. If you need an earlier result later,
  `read_file` that step file. Never call a tool again for data you already
  saved.
- Use only `write_file` and `read_file` for files. Do not use `bash`.
- **Write contracts for people.** Wherever a contract appears in the reply,
  write it as `TICKER STRIKE call|put, exp YYYY-MM-DD (stock PRICE, N% ITM|OTM)`,
  for example `MRVL 150 call, exp Jun 17 (stock 153.92, 3% ITM)`, using
  `strike`, `option_type`, `expiry` and `stock_price` from step2 (or from
  flags.json for Yesterday). Never print the raw `option_symbol` code (like
  MRVL270617C00150000) in the reply; keep it only in the step files and
  flags.json. Outside Top {{top_n}}, a shorter form is fine:
  `TICKER STRIKE call|put, exp YYYY-MM-DD`, still one contract per line.
- Before writing `Data gaps`, `read_file` step4 and check each claim against
  it. Only report a data issue when a call returned an error or no rows. If a
  value is in a step file, it is available. `iv_rank` is a 0-100 number per
  ticker from the stock screener; report the value you got.

## Steps

1. **Session and yesterday** (calls: 1 market state, at most {{top_n}} open
   interest).
   Call `mcp_unusualwhales_get_market_state` (no arguments). SESSION = its
   `date`. Then `read_file` `{{scan_dir}}/flags.json`. If it is missing or has no
   `flags` list, write `{"missing": true}` to `{{scan_dir}}/step1.json` and go
   to step 2; in the reply, `Yesterday` is exactly "flags.json not found
   (first run)". Write step1.json at most twice (here, and the screener
   fallback in step 2) and never touch it after step 2. If the first 10 characters of its `session` equal SESSION, this
   run already happened: say so and stop. Otherwise, for each contract in it
   call `mcp_unusualwhales_get_open_interest_changes` with its `ticker`,
   `limit` 100 and `fields` ["option_symbol","curr_oi","last_oi",
   "oi_diff_plain","volume"], and find the row whose `option_symbol` matches
   the contract. Mark CONFIRMED if open interest rose by at least half the saved
   volume, WEAK if it rose by less than that, DROPPED if it was flat or fell,
   UNKNOWN if the contract is not in the result. Write the marks, with the
   matched row's `last_oi`, `curr_oi` and `oi_diff_plain`, to
   `{{scan_dir}}/step1.json`.

2. **Scan** (calls: exactly 3, one each for a, b and c below; c is the only
   one that uses `min_bid_perc`). Before each call, check that you have not
   already made it with the same `type` and side.
   `mcp_unusualwhales_get_options_screener`, each with
   `date` SESSION, `issue_types` ["Common Stock","ADR"], `min_dte` "7",
   `min_premium` "{{min_premium}}", `vol_greater_oi` true, `limit` 15,
   `order` "premium", `order_direction` "desc", and
   `fields` ["ticker_symbol","option_symbol","option_type","strike","expiry",
   "stock_price","premium","volume","open_interest","ask_side_volume",
   "bid_side_volume","multileg_volume","delta","iv","next_earnings_date"]:
   - a) `type` "Calls", `min_ask_perc` "0.6"
   - b) `type` "Puts", `min_ask_perc` "0.6"
   - c) `type` "Puts", `min_bid_perc` "0.6"
   For each row compute: ask % = ask_side_volume / volume, bid % =
   bid_side_volume / volume, multi-leg % = multileg_volume / volume,
   vol/OI = volume / open_interest, DTE = expiry minus SESSION, OTM % from
   strike and stock_price. Write all rows with these values to
   `{{scan_dir}}/step2.json`.
   Then, for each contract step1 marked UNKNOWN, look for its `option_symbol`
   in the step2 rows. If it is there, compare that row's `open_interest` with
   the `open_interest` saved in flags.json and mark it CONFIRMED, WEAK or
   DROPPED by the same rule, noting "OI from screener". Update step1.json.

3. **Filter** (no calls). From step2: multi-leg % above 80 goes to
   Spreads/rolls; |delta| below 0.10 goes to Hedges; bid-side puts more than
   5% in the money go to Hedges/closing; any other contract more than 20% in
   the money (calls with strike 20% or more below stock_price, puts 20% or
   more above) goes to Hedges/closing as likely stock replacement or a
   synthetic, not a directional bet; any contract with the strike more than 50%
   out of the money goes to Excluded as "far OTM"; earnings within 14 days of SESSION go
   to Earnings flags. The rest are candidates. Shortlist at most 10 tickers,
   by candidate premium. Write to `{{scan_dir}}/step3.json`.

4. **Ticker context** (calls: 1). One `mcp_unusualwhales_get_stock_screener`
   call for all shortlisted tickers: `ticker` as one comma-separated string,
   `limit` 10, `fields` ["ticker","call_volume","put_volume",
   "avg_30_day_call_volume","avg_30_day_put_volume","prev_call_volume",
   "prev_put_volume","put_call_ratio","net_call_premium","net_put_premium",
   "net_premium","cum_dir_delta","iv_rank","next_earnings_date"].
   Per ticker compute: calls x = call_volume / avg_30_day_call_volume, puts x
   = put_volume / avg_30_day_put_volume (30-day is the only average UW
   offers), one-sided surge = one side 2x or more and the other under 1.2x.
   Net delta: if `cum_dir_delta` came back, use it and label it cumulative;
   if it did not, use the sign of `net_premium` and label it "premium proxy".
   Write to `{{scan_dir}}/step4.json`.

5. **Direction filter** (no calls). Keep tickers whose net delta (or premium
   proxy) agrees with their flagged contracts' direction; list the rest under
   Excluded with the value. Write to `{{scan_dir}}/step5.json`.

6. **Rank** (no calls; read step4 and step5 if needed). Order the remaining
   candidates by: one-sided surge; several strikes or expiries in the same
   direction; ask % above 90 (bid % for put selling); vol/OI; IV rank below
   40; no earnings before expiry. Premium only breaks ties. Keep the top
   {{top_n}} and write them to `{{scan_dir}}/step6_rank.json`.

7. **Walls** (calls: at most {{top_n}}). For exactly the {{top_n}} tickers in
   step6_rank, call `mcp_unusualwhales_get_gex_levels` once each with
   `ticker`. Right after each call, before the next one, write that ticker's
   `gamma_flip`, `call_wall` and `put_wall` to
   `{{scan_dir}}/step7_TICKER.json`. Older results may be cleared from your
   context, so build the output from these files, not from memory.

8. **Save** (no calls). Write the top {{top_n}} to `{{scan_dir}}/flags.json`
   as `{"session": SESSION, "flags": [{"ticker", "contract", "strike",
   "option_type", "expiry", "direction", "premium", "volume",
   "open_interest", "ask_pct"}]}`, where `contract` is the `option_symbol`. Write nothing else
   into it.

## When data is missing

A source that returns nothing, errors out, or is not configured is a fact to
report, not a gap to fill.

- Name every missing item explicitly in a `Data gaps` section, with the reason
  when the failure gave one.
- Continue using only the evidence actually retrieved.
- Never substitute a value from memory, from a general prior, from a
  third-party summary, or from an earlier run of this playbook. flags.json is
  only used to know which contracts to re-check.
- Never present a stale figure as current. Print SESSION in the first line.
- If a whole section has no evidence, keep its heading and write
  `no data retrieved` under it.

## Output

Plain markdown that reads well in a chat app (no wide tables), at most about
30 lines:

1. One line: SESSION, and "flow observations, not recommendations".
2. `Yesterday`: one line per contract, CONFIRMED / WEAK / DROPPED / UNKNOWN
   with the open interest change.
3. `Top {{top_n}}`: per entry, the contract in the readable form above; what the flow suggests;
   calls x / puts x; net delta and its label; confidence (high, med or low)
   and why; risks (earnings before expiry, single trade); invalidation level
   with its source (gamma flip, call wall or put wall). Use the strike only
   when that ticker's step7 file is missing, and label it "strike, no GEX".
4. `Spreads/rolls`, `Hedges`, `Earnings flags`, `Excluded`: each its own
   heading, one line per contract under it, no duplicates, at most 5 lines
   each by premium, then `+N more` when there are others.
5. `Data gaps`: only calls that errored or returned no rows, and fields that
   came back null. If there are none, write `none`.
6. `## Verdict`: the machine-readable tail, and the only section nothing may
   follow. One line per ticker in Top or Yesterday:
   `- TICKER: STATE - one short reason`, with STATE one of `BULLISH`,
   `BEARISH`, `CONFIRMED`, `WEAK`, `DROPPED`. When nothing qualified, write the
   heading with no lines under it. This section reports flow state, not
   advice: the Boundaries below still apply.

## Boundaries

- This is a factual flow briefing. No buy, sell, or hold calls, no price
  targets, no position sizing, no leverage suggestions. Invalidation levels
  are where the flow read stops holding, not trade instructions.
- Do not place, modify, or cancel any order, and do not touch a live trading
  connector.
- Use only read-only Unusual Whales tools.
- Write files only inside `{{scan_dir}}/`.
