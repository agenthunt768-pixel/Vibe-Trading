// Unusual Whales fork: short notes under a sector card's table for tickers
// with more than one trade. Rules, not a model: counts, premium, strikes,
// sides, expiries and repeated contracts. Facts only, no direction calls.
import { formatUsd } from "./summary";
import type { UnusualActivity } from "./types";

export const MAX_TICKER_NOTES = 3;

function strikeText(strike: number): string {
  return Number.isInteger(strike) ? String(strike) : String(Math.round(strike * 100) / 100);
}

function range(values: number[]): string {
  const lo = Math.min(...values);
  const hi = Math.max(...values);
  return lo === hi ? strikeText(lo) : `${strikeText(lo)} to ${strikeText(hi)}`;
}

function legs(label: string, rows: UnusualActivity[]): string {
  if (rows.length === 0) return "";
  const strikes = rows.map((r) => r.strike);
  const one = new Set(strikes).size === 1;
  return `${rows.length} ${label}${rows.length === 1 ? "" : "s"} (${one ? "strike" : "strikes"} ${range(strikes)})`;
}

export function tickerNote(ticker: string, rows: UnusualActivity[]): string {
  const premium = rows.reduce((sum, r) => sum + r.premium, 0);
  const calls = rows.filter((r) => r.optionType === "call");
  const puts = rows.filter((r) => r.optionType === "put");
  const sides = (["ask", "bid", "mid"] as const)
    .map((side) => [side, rows.filter((r) => r.side === side).length] as const)
    .filter(([, n]) => n > 0)
    .map(([side, n]) => `${n} at the ${side}`);
  const expiries = [...new Set(rows.map((r) => r.expiry))].sort();
  const expiryText = expiries.length === 1 ? `all expire ${expiries[0]}` : `expiries ${expiries[0]} to ${expiries[expiries.length - 1]}`;
  const counts = new Map<string, number>();
  for (const r of rows) {
    const key = `${strikeText(r.strike)}${r.optionType === "call" ? "C" : "P"} ${r.expiry.slice(5)}`;
    counts.set(key, (counts.get(key) ?? 0) + 1);
  }
  const repeated = [...counts].filter(([, n]) => n > 1).map(([k, n]) => `${k} x${n}`);
  const parts = [
    `${ticker}: ${rows.length} trades, ${formatUsd(premium)}.`,
    `${[legs("call", calls), legs("put", puts)].filter(Boolean).join(", ")}.`,
    `${sides.join(", ")}; ${expiryText}.`,
  ];
  if (repeated.length) parts.push(`Same contract more than once: ${repeated.join(", ")}.`);
  return parts.join(" ");
}

/** Notes for the tickers with 2+ trades in `rows`, biggest total premium first. */
export function tickerNotes(rows: UnusualActivity[], max = MAX_TICKER_NOTES): string[] {
  const byTicker = new Map<string, UnusualActivity[]>();
  for (const r of rows) byTicker.set(r.ticker, [...(byTicker.get(r.ticker) ?? []), r]);
  return [...byTicker]
    .filter(([, list]) => list.length > 1)
    .sort((a, b) => b[1].reduce((s, r) => s + r.premium, 0) - a[1].reduce((s, r) => s + r.premium, 0))
    .slice(0, max)
    .map(([ticker, list]) => tickerNote(ticker, list));
}
