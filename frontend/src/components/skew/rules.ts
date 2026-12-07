// Unusual Whales fork: rare skew setups. Each rule is a plain condition on
// the row's fields; thresholds live in SKEW_RULES. Facts only: a setup says
// what is unusual about the pricing, never which way to trade.
import type { SkewRow } from "./types";

export const SKEW_RULES = {
  extremePct: 5, // skew percentile at or below this, or at or above 100 - this
  shockZ: 2, // 1-day skew change in standard deviations
  splitZ: 1.5, // 1-week skew change for the price/skew split
  splitPricePct: 2, // 1-week price move for the price/skew split
  wingPct: 95, // 10-delta skew percentile
  wingCoreMaxPct: 80, // ...while 25-delta skew is below this
  cheapIvRank: 20,
  invertedTerm: 1, // 180-day / 30-day IV below this
  eventDays: 45, // earnings within this many days and before the expiry
  minHistoryDays: 120, // fewer days of history: percentile not trusted
};

export const SETUPS = [
  "Skew 1Y low", "Skew 1Y high", "Skew shock", "Calls over puts", "Price/skew split",
  "Wing bid", "Cheap vol at extreme", "Earnings before expiry", "Inverted term",
] as const;
export type Setup = typeof SETUPS[number];

const R = SKEW_RULES;
export const SETUP_HELP: Record<Setup, string> = {
  "Skew 1Y low": `25-delta skew at or below its ${R.extremePct}th percentile of the last year (puts cheapest vs calls)`,
  "Skew 1Y high": `25-delta skew at or above its ${100 - R.extremePct}th percentile of the last year (puts dearest vs calls)`,
  "Skew shock": `1-day skew change of ${R.shockZ}+ standard deviations`,
  "Calls over puts": "Risk reversal below zero: 25-delta calls priced above 25-delta puts",
  "Price/skew split": `Price moved ${R.splitPricePct}%+ in a week and put skew moved ${R.splitZ}+ SD the same way (both up or both down)`,
  "Wing bid": `10-delta skew at its ${R.wingPct}th percentile+ while 25-delta skew is below its ${R.wingCoreMaxPct}th`,
  "Cheap vol at extreme": `IV rank ${R.cheapIvRank} or lower while skew is at a 1-year extreme`,
  "Earnings before expiry": `Earnings within ${R.eventDays} days and before the skew expiry`,
  "Inverted term": "180-day IV below 30-day IV",
};

export function daysBetween(from: string, to: string): number {
  return Math.round((Date.parse(to) - Date.parse(from)) / 86_400_000);
}

export function skewSetups(row: SkewRow, asOf: string): Setup[] {
  const out: Setup[] = [];
  const trusted = row.historyDays >= R.minHistoryDays;
  const low = trusted && row.rr25Pct <= R.extremePct;
  const high = trusted && row.rr25Pct >= 100 - R.extremePct;
  if (low) out.push("Skew 1Y low");
  if (high) out.push("Skew 1Y high");
  if (Math.abs(row.rr25Z1d) >= R.shockZ) out.push("Skew shock");
  if (row.rr25 < 0) out.push("Calls over puts");
  if (Math.abs(row.change1wPct) >= R.splitPricePct && Math.abs(row.rr25Z1w) >= R.splitZ
    && Math.sign(row.change1wPct) === Math.sign(row.rr25Z1w)) out.push("Price/skew split");
  if (trusted && row.rr10Pct >= R.wingPct && row.rr25Pct < R.wingCoreMaxPct) out.push("Wing bid");
  if ((low || high) && row.ivRank <= R.cheapIvRank) out.push("Cheap vol at extreme");
  if (row.earnings) {
    const d = daysBetween(asOf, row.earnings);
    if (d >= 0 && d <= R.eventDays && row.earnings <= row.expiry) out.push("Earnings before expiry");
  }
  if (row.termSlope < R.invertedTerm) out.push("Inverted term");
  return out;
}

const pts = (v: number) => `${v > 0 ? "+" : ""}${v.toFixed(1)}`;

/** One factual line per row: what is unusual, with the numbers behind it. */
export function skewNote(row: SkewRow, asOf: string): string {
  const s = skewSetups(row, asOf);
  const parts: string[] = [];
  if (s.includes("Skew 1Y low") || s.includes("Skew 1Y high")) parts.push(`25-delta skew ${pts(row.rr25)} pts is at P${Math.round(row.rr25Pct)} of ${row.historyDays} days`);
  if (s.includes("Calls over puts")) parts.push(`calls priced over puts by ${Math.abs(row.rr25).toFixed(1)} pts`);
  if (s.includes("Skew shock")) parts.push(`skew moved ${pts(row.rr25Chg1d)} pts in a day (${pts(row.rr25Z1d)} SD)`);
  if (s.includes("Price/skew split")) parts.push(`price ${pts(row.change1wPct)}% and skew ${pts(row.rr25Chg1w)} pts over the week`);
  if (s.includes("Wing bid")) parts.push(`10-delta skew at P${Math.round(row.rr10Pct)} while 25-delta is P${Math.round(row.rr25Pct)}`);
  if (s.includes("Cheap vol at extreme")) parts.push(`IV rank ${Math.round(row.ivRank)}`);
  if (s.includes("Earnings before expiry")) parts.push(`earnings ${row.earnings} before the ${row.expiry} expiry`);
  if (s.includes("Inverted term")) parts.push(`180d/30d IV ${row.termSlope.toFixed(2)}`);
  if (!parts.length) return "";
  const text = parts.join("; ");
  return text.charAt(0).toUpperCase() + text.slice(1) + ".";
}
