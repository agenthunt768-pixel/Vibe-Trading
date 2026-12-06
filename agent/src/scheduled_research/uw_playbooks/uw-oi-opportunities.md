---
name: UW New Open Interest Opportunities
description: Daily Unusual Whales scan of where the most new option open interest was opened. For the top tickers it lists each big strike, grouped by expiry, with three days of history per strike (OI, ask/bid volume, buyers vs writers estimate, delta, net delta, bid-ask and fill cost). Fields only, no bullish/bearish call.
markets: [us]
suggested_schedule: "0 21 * * 1-5"
suggested_timezone: Asia/Singapore
data_capabilities:
  - Unusual Whales market-wide and per-ticker open interest changes per contract (latest session only)
  - Unusual Whales per-contract daily history (open interest, volume by side, delta, quotes, average fill)
  - Unusual Whales per-ticker daily options summary (call and put volume by side, premiums)
  - Reading and writing small JSON files between steps and between runs
variables:
  top_tickers: "5"
  strikes_per_ticker: "5"
  min_new_oi: "1000"
  scan_dir: "~/.vibe-trading/uploads/oi-opps"
  force: "no"
---

# UW new open interest: fields for review

Resolve the current date and time from the run environment on every run. This
text is stored once and replayed, so it has no date of its own. Take the
session dates from the first tool result: D = `last_date` (the latest session
whose closing open interest is known) and NEXT = `curr_date`. D-1 and D-2 are
the two trading sessions before D, taken from the contract history rows.

This run reports fields. It does **not** decide whether anything is bullish
or bearish: a new call or put position can sit on either the buy or the sell
side, and the reader makes that call. Never write bullish, bearish, or a
direction anywhere in the reply.

## Tools and fields

First call `load_tools` with these exact names (full prefix, nothing else):
`mcp_unusualwhales_get_open_interest_changes`,
`mcp_unusualwhales_get_historic_chains`,
`mcp_unusualwhales_get_ticker_ohlc_latest_or_date`.

Always pass `fields` (it is handled locally and keeps the columns listed;
names not in the result are ignored, so use exactly these):

- **OI changes** `mcp_unusualwhales_get_open_interest_changes`. Arguments:
  `ticker_symbol` (optional, one ticker), `issue_types` ["Common Stock","ADR"],
  `limit` 50. There is no `date` argument: it always returns the latest
  session. `fields` ["option_symbol","underlying_symbol","last_date",
  "curr_date","last_oi","curr_oi","oi_diff_plain","volume",
  "prev_ask_volume","prev_bid_volume","prev_mid_volume",
  "prev_multi_leg_volume","prev_total_premium","stock_price",
  "next_earnings_date"].
- **Contract history** `mcp_unusualwhales_get_historic_chains`. Arguments:
  `option_symbol` (one contract), `limit` 4. Returns one row per trading
  day, newest first. `fields` ["date","open_interest","volume","ask_volume",
  "bid_volume","mid_volume","delta","avg_price","nbbo_bid","nbbo_ask",
  "implied_volatility"]. A row's `open_interest` is the OI at the **start**
  of that day.
- **Ticker days** `mcp_unusualwhales_get_ticker_ohlc_latest_or_date`.
  Arguments: `ticker`, `date` D (first 10 characters), `limit` 3. `fields`
  ["date","close","call_volume_ask_side","call_volume_bid_side",
  "put_volume_ask_side","put_volume_bid_side","call_premium","put_premium",
  "net_premium"].

## Rules

- **Each call once.** The budget is in each step. Right after every call,
  before anything else, `write_file` its rows to the file named in that
  step, using the full path starting `{{scan_dir}}/`. Older results may be
  cleared from your context, so build everything from these files with
  `read_file`. Never call a tool again for data you already saved, and write
  each step file once.
- Every call returns at most 50 rows. That is normal, never a data gap.
- `{{scan_dir}}/` may still hold step and report files from earlier runs.
  Never read them: the only earlier file you may read is history.json.
  Every step file and report file used in this reply must be written by
  this run, from tool calls made in this run. Do not use `bash` to look
  around the folder or at earlier runs.
- Use only `write_file` and `read_file` for files. Do not use `bash` or web
  search.
- Decode contracts from `option_symbol` (`TICKER YYMMDD C|P STRIKE*1000`, e.g.
  MSFT270219C00505000 = MSFT, expiry 27-02-19, call, strike 505). In the reply
  write a strike as `505C` / `95P` and an expiry in full as YYYY-MM-DD.
  Never print the raw `option_symbol`.

## Steps

1. **Market-wide OI changes** (calls: 1). OI changes with no
   `ticker_symbol`. Save to `{{scan_dir}}/step1_market.json`. Then
   `read_file` `{{scan_dir}}/history.json` exactly once in the whole run. If
   it exists and its `next` equals the first 10 characters of NEXT:
   - FORCE is `{{force}}`. If FORCE is `no`, this run already happened: say
     so in one line and stop.
   - If FORCE is `yes`, continue with every step as normal (a forced rerun
     of the same session), and say "forced rerun" in the first line.
   Otherwise add `"history"` to step1_market.json: its `tickers` list, or
   `"first run"` if the read said not found. Use only `ticker` and `days`
   from it and ignore any other fields an older history.json may carry
   (never print or mention them). A missing history.json is the normal first
   run, not a data gap: never mention it in Data gaps. Do not read
   history.json again.

2. **Pick tickers** (no calls). From step1 keep rows with `oi_diff_plain` >
   0. Drop index and ETF underlyings: SPX, SPXW, XSP, NDX, NDXP, RUT, VIX,
   VIXW, SPY, QQQ, IWM, DIA, TLT, HYG, LQD, GLD, SLV, USO, UNG, XLE, XLF, XLK,
   XLV, XLI, XLY, XLP, XLU, XLB, XLRE, XLC, SMH, SOXL, SOXS, TQQQ, SQQQ, ARKK,
   KRE, XBI, EEM, EFA, FXI, KWEB, GDX, IBIT, ETHA, IEF, IEI, SHY, TBT, TMF,
   BITO, UVXY, VXX, SVXY, and any other symbol you are sure is an ETF or index
   (list those under Data gaps as "excluded as ETF"). Group by
   `underlying_symbol`: new OI = sum `oi_diff_plain`, premium = sum
   `prev_total_premium`. Keep tickers with new OI >= {{min_new_oi}} and at
   least 2 contracts, order by premium, take the top {{top_tickers}}. Write
   to `{{scan_dir}}/step2_tickers.json`.

3. **One ticker at a time** (calls per ticker: 1 OI changes, 1 ticker
   days, at most {{strikes_per_ticker}} contract history). Finish steps 3a
   to 3e for the first ticker in step2, then start the next ticker. Never
   batch calls across tickers.
   a) OI changes with `ticker_symbol` TICKER. Write to
      `{{scan_dir}}/step3_TICKER.json` at once. Pick the
      {{strikes_per_ticker}} contracts with the largest `oi_diff_plain` > 0.
      If the call fails, pick from that ticker's step1 rows and note it
      under Data gaps.
   b) Ticker days with `ticker` TICKER, `date` = D (the `last_date`, NOT
      NEXT), `limit` 3. Write to `{{scan_dir}}/step4_days_TICKER.json` at
      once. Its rows are D-2, D-1 and D.
   c) Contract history for each picked contract, one at a time. Write each
      result to `{{scan_dir}}/step5_OPTIONSYMBOL.json` right after its call.
   d) Compute, from the step5 files of this ticker. History rows are newest
      first: NEXT, D, D-1, D-2. For each day X of D-2, D-1, D (row X and the
      row of the day after X):
      - OI at start = row X `open_interest`; OI added = next day's
        `open_interest` - row X `open_interest`
      - volume, ask vol = `ask_volume`, bid vol = `bid_volume`, mid vol =
        `mid_volume`
      - when OI added > 0 and ask vol + bid vol > 0: buyers est. = OI added
        x ask vol / (ask vol + bid vol), writers est. = OI added - buyers
        est., each rounded to the nearest 10 with `~`; when OI added <= 0
        write `net closed` in both
      - delta = `delta` (2 decimals); net delta = (ask vol - bid vol) x
        delta x 100, rounded to the nearest 100, with a sign
      - bid / ask = `nbbo_bid` / `nbbo_ask`; bid-ask cost = (ask - bid) x
        100 per contract with spread % of mid, as `$15 (1.8%)`; `n/a` when a
        quote is missing or zero
      - filled cost = `avg_price` x 100 per contract and `avg_price` x
        volume x 100 in total, as `$1,633 · $38.0M`
      A fourth row, NEXT, has OI at start = NEXT row `open_interest`, OI
      added, buyers and writers `pending`, and the other columns from the
      NEXT row. Missing values are `n/a`. Net delta per day for the ticker
      = sum over its picked contracts.
   e) Render this ticker's section in markdown, exactly in the shape of the
      template under Output, and `write_file` it to
      `{{scan_dir}}/report_TICKER.md`. Then go to the next ticker.

4. **Save** (no calls). Repeat = "Nth day" when the ticker was also in the
   last saved run (from `"history"` in step1_market.json), "new" otherwise,
   "first run" when there was no history. On a forced rerun of the same
   session, keep each listed ticker's `days` unchanged (do not add 1).
   Write `{{scan_dir}}/history.json` as `{"next": NEXT first 10
   characters, "d": D first 10 characters, "tickers": [{"ticker",
   "new_oi", "days"}]}`, replacing the whole file. Write nothing else into
   it.

5. **Reply** (no calls). `read_file` each `report_TICKER.md` in step2
   order and build the reply as described under Output. Copy each report
   file into the reply unchanged: do not summarise, shorten, merge or
   reorder it, and do not add any other tables or contract lists.

## When data is missing

A source that returns nothing, errors out, or is not configured is a fact to
report, not a gap to fill.

- Name every missing item explicitly in a `Data gaps` section, with the reason
  when the failure gave one.
- Continue using only the evidence actually retrieved.
- Never substitute a value from memory, from a general prior, from a
  third-party summary, or from an earlier run of this playbook. history.json
  is only used for the Repeat note and the rerun guard.
- Never present a stale figure as current. Print D and NEXT in the first line.
- If a whole section has no evidence, keep its heading and write
  `no data retrieved` under it.

## Output

The reply is exactly these parts, in this order, and nothing else (no
"files written" list, no extra summary, no raw `option_symbol` codes):

1. One line: `D = <weekday date> · NEXT <weekday date> · open interest
   fields for review, not recommendations` (add ` · forced rerun` when
   forced).
2. `### Tickers`, one line per ticker: `TICKER · stock $P · new OI on D N ·
   premium $Z · earnings YYYY-MM-DD · repeat`.
3. Each `report_TICKER.md`, unchanged, in step2 order.
4. `### Notes`, one line each: buyers/writers are estimates from ask vs bid
   volume; net delta = (ask vol - bid vol) x delta x 100 and assumes ask =
   bought, bid = sold; filled cost covers all of that day's volume, not only
   new contracts; NEXT's OI change is pending. Add one line per contract where
   mid vol is more than 30% of volume ("large mid volume, side split
   unreliable").
5. `### Data gaps`: only calls that errored or returned no rows, requested
   fields that came back missing, and symbols excluded as ETF by judgement.
   Otherwise `none`.
6. `## Verdict`: the machine-readable tail, and the only section nothing may
   follow. One line per ticker: `- TICKER: WATCH - new OI N on D`. When
   nothing qualified, write the heading with no lines under it. This is a
   list of what was scanned, not advice: the Boundaries below still apply.

**Template for one report_TICKER.md** (angle brackets are placeholders;
days as weekday + month + day, e.g. `Tue Dec 1`; thousands separators).
Expiries nearest first. Inside an expiry, calls first, then strike
ascending. One `#####` strike heading and one table per picked contract:

```
### <TICKER>

**Ticker days**

| Day | Close | Call ask vol | Call bid vol | Put ask vol | Put bid vol | Net premium | Net delta (picked strikes) |
|---|---|---|---|---|---|---|---|
| <D-2> | <close> | <n> | <n> | <n> | <n> | <$> | <n> |
| <D-1> | <close> | <n> | <n> | <n> | <n> | <$> | <n> |
| <D> | <close> | <n> | <n> | <n> | <n> | <$> | <n> |

#### Exp <expiry YYYY-MM-DD>

##### <strike, e.g. 125P>

| Day | OI at start | OI added | Volume (ask / bid / mid) | Opened by buyers (est.) | Opened by writers (est.) | Delta | Net delta | Bid / Ask | Bid-ask cost | Filled cost |
|---|---|---|---|---|---|---|---|---|---|---|
| <D-2> | <n> | <n> | <vol> (<ask> / <bid> / <mid>) | ~<n> | ~<n> | <0.00> | <n> | <bid> / <ask> | $<n> (<x>%) | $<n> · $<total> |
| <D-1> | ... |
| <D> | ... |
| <NEXT> (pending) | <n> | pending | <vol> (<ask> / <bid> / <mid>) | pending | pending | <0.00> | <n> | <bid> / <ask> | $<n> (<x>%) | $<n> · $<total> |

##### <next strike in the same expiry>
...

#### Exp <next expiry>
...
```

## Boundaries

- This is a factual data briefing. No buy, sell, or hold calls, no price
  targets, no position sizing, no leverage suggestions, and no bullish or
  bearish labels.
- Do not place, modify, or cancel any order, and do not touch a live trading
  connector.
- Use only the read-only Unusual Whales tools above.
- Write files only inside `{{scan_dir}}/`.
