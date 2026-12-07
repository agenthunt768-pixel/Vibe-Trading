// Unusual Whales fork: Skew scanner data shapes. Demo data and (later) live
// UW data both fill these. Skew is UW's risk reversal (put IV minus call IV at
// the same absolute delta) from /api/stock/{t}/historical-risk-reversal-skew,
// in vol points; positive means puts cost more than calls.

export interface SkewRow {
  ticker: string;
  kind: "stock" | "etf";
  last: number;
  change1wPct: number; // stock price change over 1 week, %
  earnings?: string; // next earnings date, YYYY-MM-DD
  expiry: string; // the monthly expiry the skew is read from
  rr25: number; // 25-delta risk reversal, vol points
  rr25Pct: number; // percentile of rr25 in its own last year (0-100)
  rr25Chg1d: number; // vol points
  rr25Z1d: number; // 1-day change in standard deviations of daily changes
  rr25Chg1w: number; // vol points
  rr25Z1w: number;
  rr10: number; // 10-delta (wing) risk reversal, vol points
  rr10Pct: number;
  iv30: number; // 30-day implied vol, %
  ivRank: number; // 0-100, 1 year
  vrp: number; // IV minus realized vol, vol points
  termSlope: number; // 180-day IV / 30-day IV; below 1 = inverted
  rv: number; // realized vol, %
  historyDays: number; // days of skew history behind the percentile
}
