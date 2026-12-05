---
name: UW New Open Interest Opportunities
description: Daily Unusual Whales scan of where new option open interest was opened. Finds the tickers with the largest one-sided new positioning, then shows per-strike tables of OI opened by buyers vs writers (estimated from ask vs bid volume).
markets: [us]
suggested_schedule: "0 21 * * 1-5"
suggested_timezone: Asia/Singapore
data_capabilities:
  - Unusual Whales market-wide open interest changes per contract (OI before and after a session, OI added, and that session's ask, bid, mid and multi-leg volume)
  - Unusual Whales open interest changes per ticker and per contract
  - Reading and writing small JSON files between steps and between runs
variables:
  top_tickers: "5"
  strikes_per_ticker: "8"
  min_new_oi: "1000"
  scan_dir: "~/.vibe-trading/uploads/oi-opps"
---

# UW new open interest opportunities

Resolve the current date and time from the run environment on every run. This
text is stored once and replayed, so it has no date of its own. Take the
session dates from the first tool result: D = `last_date` (the session the
positions were opened in) and NEXT = `curr_date` (the session whose opening
OI reflects them). Use these everywhere.

## What this measures

Open interest for session D is only published before session NEXT. For each
contract `mcp_unusualwhales_get_open_interest_changes` gives `last_oi` (OI at
the start of D), `oi_diff_plain` (OI added during D), `curr_oi` (OI at the
start of NEXT), and D's `prev_ask_volume` (traded at the ask: buyers paying up)
and `prev_bid_volume` (traded at the bid: sellers and writers).

Buyer/writer split, per contract, only when `oi_diff_plain` > 0 and
sided = `prev_ask_volume` + `prev_bid_volume` > 0:
buyers est. = `oi_diff_plain` x `prev_ask_volume` / sided, writers est. =
`oi_diff_plain` - buyers est. This is an estimate from trade side, not a
record of who opened each contract. Label it "est." everywhere.

## Costs per contract

Both come from the same call, no extra calls.
- **Bid-ask cost**: `last_bid` and `last_ask` are the last quote of session
  D (per share). Bid-ask cost = (`last_ask` - `last_bid`) x 100, in $ per
  contract, and spread % = (`last_ask` - `last_bid`) / mid x 100, with mid
  = (`last_bid` + `last_ask`) / 2. Write it as `$15 (1.8%)`. If either quote
  is missing or zero, write `n/a`.
- **Order filled cost**: `avg_price` is the volume-weighted average fill on
  D (per share). Avg fill = `avg_price` x 100 in $ per contract; total filled
  = `prev_total_premium`. Write it as `$1,633 · $38.0M`. Both cover all of
  D's volume in that contract, not only the newly opened contracts; say so
  once in the notes.

## Rules

- First call `load_tools` with this exact name (full prefix, nothing else):
  `mcp_unusualwhales_get_open_interest_changes`.
- **Always pass `fields`**, exactly this list:
  ["option_symbol","underlying_symbol","last_date","curr_date","last_oi",
  "curr_oi","oi_diff_plain","volume","prev_ask_volume","prev_bid_volume",
  "prev_mid_volume","prev_multi_leg_volume","prev_total_premium",
  "last_bid","last_ask","avg_price"].
  Unknown field names are dropped silently, so never invent one. If a field
  is missing, check `uw_trim.available_fields` and report it under Data gaps.
- Every call returns at most 50 rows (the server's cap). That is normal: pass
  `limit` 50 and never report the row count as a gap.
- **Call budget: 1 market-wide call, then at most {{top_tickers}} per-ticker
  calls, each made once.** Right after every call, before anything else,
  `write_file` its rows to the file named in that step, using the full path
  starting `{{scan_dir}}/`. Older results may be cleared from your context, so
  build everything from these files with `read_file`. Never call the tool
  again for data you already saved.
- Write each step file once. Use only `write_file` and `read_file` for files. Do not use `bash` or web
  search.
- Decode contracts from `option_symbol` (`TICKER YYMMDD C|P STRIKE*1000`, e.g.
  MSFT240315C00350000 = MSFT, expiry 24-03-15, call, strike 350). In the reply
  write a strike as `350C` / `95P`, and always write an expiry in full as
  YYYY-MM-DD (never "Feb-27" style). Never print the raw `option_symbol`.
- A "spread row" is a contract with `prev_multi_leg_volume` / `volume` > 0.5.
  Its ask/bid side says little about direction, so it counts half in every
  lean below.

## Steps

1. **Market-wide detection** (calls: 1).
   `mcp_unusualwhales_get_open_interest_changes` with no ticker (market-wide),
   `limit` 50, `order` "desc", and the `fields` above. Save to
   `{{scan_dir}}/step1_market.json`. If the tool refuses without a ticker,
   report that under Data gaps, write `no data retrieved` under Opportunities
   and Tables, and stop after the Verdict heading.
   Then `read_file` `{{scan_dir}}/history.json`, exactly once in the whole
   run. If it exists and its `next` equals the first 10 characters of NEXT,
   this run already happened: say so and stop. If it exists, copy its
   `tickers` list into step1_market.json under `"history"`; if the read says
   not found, write `"history": "first run"` there. A missing history.json
   is the normal first run, not a data gap: never mention it in Data gaps
   and never describe it as lost or unreadable. Later steps use the
   `"history"` value from step1_market.json and do not read history.json
   again.

2. **Rank tickers** (no calls). From step1 rows keep `oi_diff_plain` > 0.
   Drop index and ETF underlyings: SPX, SPXW, XSP, NDX, NDXP, RUT, VIX, VIXW,
   SPY, QQQ, IWM, DIA, TLT, HYG, LQD, GLD, SLV, USO, UNG, XLE, XLF, XLK, XLV,
   XLI, XLY, XLP, XLU, XLB, XLRE, XLC, SMH, SOXL, SOXS, TQQQ, SQQQ, ARKK,
   KRE, XBI, EEM, EFA, FXI, KWEB, GDX, IBIT, ETHA, IEF, IEI, SHY, TBT, TMF,
   BITO, UVXY, VXX, SVXY, and any symbol ending in "W" that matches one of
   these plus "W". Also drop any other symbol you are sure is an ETF or
   index; list each one dropped this way under Data gaps as "excluded as
   ETF". Per row compute buyers est. and writers est. as above. Group by
   `underlying_symbol`:
   - new OI = sum `oi_diff_plain`; contracts = rows; premium = sum
     `prev_total_premium`
   - bull = call buyers est. + put writers est.
   - bear = put buyers est. + 0.5 x call writers est. (call writing is often
     covered calls, so it counts half)
   - spread rows count at half weight in bull and bear
   - lean = BULLISH if bull >= 60% of (bull + bear), BEARISH if bear >= 60%,
     otherwise MIXED
   Keep tickers with new OI >= {{min_new_oi}} and at least 2 contracts.
   Order: BULLISH or BEARISH before MIXED, then by premium. Take the top
   {{top_tickers}}. Write them, with these numbers, to
   `{{scan_dir}}/step2_rank.json`.

3. **Per-ticker strikes** (calls: one per ticker in step2, at most
   {{top_tickers}}). For each ticker, `mcp_unusualwhales_get_open_interest_changes`
   with `ticker` TICKER, `limit` 50, `order` "desc", the same `fields`.
   Immediately `write_file` to `{{scan_dir}}/step3_TICKER.json`, then go to
   the next ticker. If a call fails, use that ticker's step1 rows instead and
   note it under Data gaps.

4. **Tables** (no calls; `read_file` each step3 file). Per ticker, keep the
   {{strikes_per_ticker}} contracts with the largest `oi_diff_plain` > 0.
   Group by expiry, nearest first; within an expiry, calls first, then strike
   ascending. Per row: buyers est. and writers est., rounded to the nearest
   10 with a `~` prefix ("no sided volume" when sided = 0). Footnote a row
   when `prev_multi_leg_volume` / `volume` > 0.5 ("mostly spreads") or
   `prev_mid_volume` / `volume` > 0.3 ("large mid volume"), and when
   `last_oi` + `oi_diff_plain` differs from `curr_oi` (show values as
   returned). Per ticker, totals over the shown rows only: OI at start of
   D, added, buyers est. and writers est. (each also as a % of their sum),
   OI at start of NEXT, and spread % = added OI in spread rows / added.
   Then recompute bull, bear and lean (rules of step 2, spread rows at half
   weight) from these same shown rows. These totals and this lean are the
   only ones used in the reply, so the Opportunities line, the table total
   and the Verdict always agree. Write to `{{scan_dir}}/step4_tables.json`.

5. **Save** (no calls). `read_file` history.json if it exists (from step 1).
   Repeat = "2nd day" (or "Nth day") when the ticker had the same lean in the
   last saved run (from the `"history"` value in step1_market.json),
   otherwise "new"; "first run" when there was no history. Then write `{{scan_dir}}/history.json` as
   `{"next": NEXT first 10 characters, "d": D first 10 characters,
   "tickers": [{"ticker", "lean", "new_oi", "buyers_pct", "days"}]}` where
   `days` is the streak count. Write nothing else into it.

## When data is missing

A source that returns nothing, errors out, or is not configured is a fact to
report, not a gap to fill.

- Name every missing item explicitly in a `Data gaps` section, with the reason
  when the failure gave one.
- Continue using only the evidence actually retrieved.
- Never substitute a value from memory, from a general prior, from a
  third-party summary, or from an earlier run of this playbook. history.json
  is only used for the Repeat column and the rerun guard.
- Never present a stale figure as current. Print D and NEXT in the first line.
- If a whole section has no evidence, keep its heading and write
  `no data retrieved` under it.

## Output

Plain markdown for a chat app.

1. One line: `D = <weekday date> → NEXT <weekday date> · new open interest,
   flow estimates, not recommendations`.
2. `### Opportunities`: one line per ranked ticker:
   `TICKER · LEAN · new OI N · buyers ~X% / writers ~Y% · spreads S% · repeat`
   using the step4 totals, and one short clause on what drove the lean (e.g.
   "call buyers at 150C and 160C, exp YYYY-MM-DD"). Add "(mostly spreads,
   low confidence)" when spreads is above 60%.
3. `### Tables`: for each ticker, a `#### TICKER` heading and, per expiry, a
   line `Exp YYYY-MM-DD` and a markdown table with exactly these columns:
   | Strike | OI at start of <D weekday> | Added <D weekday> | Opened by buyers (est.) | Opened by writers (est.) | OI at start of <NEXT weekday> | Bid / Ask | Bid-ask cost | Filled cost |
   Thousands separators. After the last expiry table of a ticker, one line:
   `**Total (shown strikes):** OI at start of <D weekday> N · added N ·
   buyers ~N (X%) · writers ~N (Y%) · OI at start of <NEXT weekday> N ·
   total filled $N`. Bid / Ask cells as `16.20 / 16.50` (per share).
   Do not put the total as a loose table row. Footnotes under it, one line
   each; when every row is a spread row, write one line "all rows mostly
   spreads" instead of listing each.
4. `### Data gaps`: only tool calls that errored or returned no rows,
   requested fields that came back missing, and symbols excluded as ETF by
   judgement. Do not restate the estimate caveat or describe history.json
   here. Otherwise `none`.
5. `## Verdict`: the machine-readable tail, and the only section nothing may
   follow. One line per ranked ticker: `- TICKER: STATE - one short reason`,
   with STATE one of `BULLISH`, `BEARISH`, `MIXED`. When nothing qualified,
   write the heading with no lines under it. This section reports flow state,
   not advice: the Boundaries below still apply.

## Boundaries

- This is a factual flow briefing. No buy, sell, or hold calls, no price
  targets, no position sizing, no leverage suggestions.
- Do not place, modify, or cancel any order, and do not touch a live trading
  connector.
- Use only the read-only Unusual Whales tool above.
- Write files only inside `{{scan_dir}}/`.
