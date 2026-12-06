---
name: UW New Open Interest Opportunities
description: Daily Unusual Whales scan of where the most new option open interest was opened. For the top tickers it lists each big strike, grouped by expiry, with three days of history per strike (OI, ask/bid volume, buyers vs writers estimate, delta, net delta, bid-ask and fill cost). Fields only, no bullish/bearish call. Built by the uw_oi_report tool.
markets: [us]
suggested_schedule: "0 21 * * 1-5"
suggested_timezone: Asia/Singapore
data_capabilities:
  - The local uw_oi_report tool, which reads Unusual Whales open interest changes, per-contract daily history and per-ticker options volume, and renders the report sections
variables:
  top_tickers: "5"
  strikes_per_ticker: "5"
  min_new_oi: "1000"
  force: "false"
---

# UW new open interest: fields for review

Resolve the current date and time from the run environment on every run. This
text is stored once and replayed, so it has no date of its own. The session
dates come from the tool's output; do not compute or change them.

The `uw_oi_report` tool does all data work and writes every table. Your job is
to call it and paste what it returns, unchanged. It keeps its state in
`~/.vibe-trading/uploads/oi-opps/history.json` and `scan.json`; do not read or
write those files yourself.

## Steps

1. Call `load_tools` with exactly `["uw_oi_report"]`.
2. Call `uw_oi_report` once with `action` "scan", `top_tickers`
   {{top_tickers}}, `strikes_per_ticker` {{strikes_per_ticker}},
   `min_new_oi` {{min_new_oi}}, `force` {{force}}.
   - `status` "already_done": reply with one line saying this session was
     already scanned, then the `## Verdict` heading with no lines, and stop.
   - `status` "error": reply with one line naming the error, a
     `### Data gaps` section repeating it, then the `## Verdict` heading with
     no lines, and stop.
   - `status` "ok": note its `tickers` list, `header_markdown` and
     `footer_markdown`.
3. For each ticker in that list, in order, call `uw_oi_report` with
   `action` "ticker" and `ticker` TICKER. Each returns `markdown` for that
   ticker. Call each ticker once.
4. Reply. The reply is exactly: `header_markdown`, then each ticker's
   `markdown` in list order, then `footer_markdown`. Paste each piece
   unchanged: do not summarise, shorten, reorder, reformat or add tables,
   notes or commentary. No other tool calls.

## When data is missing

A source that returns nothing, errors out, or is not configured is a fact to
report, not a gap to fill.

- The tool lists every missing item in the `Data gaps` section of
  `footer_markdown`; keep it as returned.
- Continue using only the evidence actually retrieved.
- Never substitute a value from memory, from a general prior, from a
  third-party summary, or from an earlier run.
- Never present a stale figure as current. The first line of
  `header_markdown` prints D and NEXT.
- If a ticker call fails, put `no data retrieved` under a `### TICKER`
  heading in its place and add the error to Data gaps.

## Output

`header_markdown` (first line with D and NEXT, `### Tickers`), then one
section per ticker (`### TICKER`, a ticker days table, then `#### Exp
YYYY-MM-DD` headings, each with `##### strike` headings and one history
table per strike), then `footer_markdown` (`### Notes`, `### Data gaps`, and
`## Verdict` with one `- TICKER: WATCH - new OI N on D` line per ticker).
`## Verdict` is the machine-readable tail and the only section nothing may
follow. It lists what was scanned, not advice: the Boundaries below still
apply.

## Boundaries

- This is a factual data briefing. No buy, sell, or hold calls, no price
  targets, no position sizing, no leverage suggestions, and no bullish or
  bearish labels.
- Do not place, modify, or cancel any order, and do not touch a live trading
  connector.
- Use only the `uw_oi_report` tool.
