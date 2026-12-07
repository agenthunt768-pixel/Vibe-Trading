// Unusual Whales fork: made-up Skew scanner rows to show the layout. Not
// market data. Live rows will come from UW's risk-reversal skew endpoint plus
// the stock screener (IV30, IV rank, VRP, 180/30 steepness, earnings).
import type { SkewRow } from "./types";

export const SKEW_DEMO_AS_OF = "2026-12-04";
export const SKEW_DEMO_EXPIRY = "2027-01-15";

const row = (r: Omit<SkewRow, "expiry" | "historyDays"> & Partial<Pick<SkewRow, "expiry" | "historyDays">>): SkewRow =>
  ({ expiry: SKEW_DEMO_EXPIRY, historyDays: 250, ...r });

export const SKEW_DEMO_ROWS: SkewRow[] = [
  row({ ticker: "SPY", kind: "etf", last: 683.2, change1wPct: 0.8, rr25: 4.6, rr25Pct: 72, rr25Chg1d: 0.2, rr25Z1d: 0.4, rr25Chg1w: -0.3, rr25Z1w: -0.3, rr10: 11.8, rr10Pct: 97, iv30: 17.2, ivRank: 31, vrp: -8.9, termSlope: 1.07, rv: 31.2 }),
  row({ ticker: "QQQ", kind: "etf", last: 612.4, change1wPct: 1.4, rr25: 4.1, rr25Pct: 77, rr25Chg1d: 0.1, rr25Z1d: 0.2, rr25Chg1w: 0.2, rr25Z1w: 0.2, rr10: 9.6, rr10Pct: 71, iv30: 19.8, ivRank: 36, vrp: -6.4, termSlope: 1.05, rv: 26.2 }),
  row({ ticker: "IWM", kind: "etf", last: 251.6, change1wPct: 2.6, rr25: 3.9, rr25Pct: 96, rr25Chg1d: 0.6, rr25Z1d: 1.3, rr25Chg1w: 1.4, rr25Z1w: 1.9, rr10: 8.2, rr10Pct: 88, iv30: 21.4, ivRank: 18, vrp: -2.1, termSlope: 1.03, rv: 23.5 }),
  row({ ticker: "GLD", kind: "etf", last: 391.8, change1wPct: 3.1, rr25: -1.8, rr25Pct: 6, rr25Chg1d: -0.4, rr25Z1d: -1.1, rr25Chg1w: -1.2, rr25Z1w: -1.4, rr10: -2.9, rr10Pct: 9, iv30: 19.1, ivRank: 77, vrp: 5.2, termSlope: 0.97, rv: 13.9 }),
  row({ ticker: "AAPL", kind: "stock", last: 284.1, change1wPct: 1.2, earnings: "2027-02-04", rr25: 2.1, rr25Pct: 41, rr25Chg1d: 0.1, rr25Z1d: 0.2, rr25Chg1w: -0.2, rr25Z1w: -0.3, rr10: 5.0, rr10Pct: 38, iv30: 23.6, ivRank: 38, vrp: 7.8, termSlope: 1.15, rv: 19.1 }),
  row({ ticker: "XOM", kind: "stock", last: 118.9, change1wPct: -2.4, earnings: "2027-01-29", expiry: "2027-02-19", rr25: 0.6, rr25Pct: 3, rr25Chg1d: -0.9, rr25Z1d: -2.3, rr25Chg1w: -1.6, rr25Z1w: -1.8, rr10: 1.9, rr10Pct: 5, iv30: 27.5, ivRank: 49, vrp: 9.0, termSlope: 0.99, rv: 23.0 }),
  row({ ticker: "COIN", kind: "stock", last: 268.4, change1wPct: -9.8, earnings: "2027-02-11", rr25: 6.9, rr25Pct: 99, rr25Chg1d: 1.8, rr25Z1d: 2.6, rr25Chg1w: 3.9, rr25Z1w: 2.4, rr10: 12.1, rr10Pct: 98, iv30: 94.5, ivRank: 93, vrp: 1.9, termSlope: 0.92, rv: 73.3 }),
  row({ ticker: "PEP", kind: "stock", last: 138.2, change1wPct: -1.3, earnings: "2027-02-02", rr25: -0.4, rr25Pct: 2, rr25Chg1d: -0.5, rr25Z1d: -1.6, rr25Chg1w: -1.1, rr25Z1w: -1.5, rr10: 0.8, rr10Pct: 4, iv30: 18.4, ivRank: 12, vrp: 6.0, termSlope: 1.09, rv: 12.4 }),
  row({ ticker: "CRM", kind: "stock", last: 180.2, change1wPct: -3.4, rr25: 1.2, rr25Pct: 4, rr25Chg1d: -0.3, rr25Z1d: -0.7, rr25Chg1w: -1.4, rr25Z1w: -1.7, rr10: 2.6, rr10Pct: 10, iv30: 29.0, ivRank: 15, vrp: -7.0, termSlope: 1.12, rv: 36.0 }),
  row({ ticker: "CRWD", kind: "stock", last: 267.3, change1wPct: 6.2, rr25: 1.5, rr25Pct: 24, rr25Chg1d: 0.3, rr25Z1d: 0.5, rr25Chg1w: 1.9, rr25Z1w: 1.7, rr10: 4.4, rr10Pct: 96, iv30: 41.2, ivRank: 58, vrp: 13.0, termSlope: 1.01, rv: 28.2 }),
  row({ ticker: "DKNG", kind: "stock", last: 17.7, change1wPct: -0.4, rr25: 1.9, rr25Pct: 23, rr25Chg1d: 0.1, rr25Z1d: 0.1, rr25Chg1w: 0.0, rr25Z1w: 0.0, rr10: 4.0, rr10Pct: 30, iv30: 48.0, ivRank: 44, vrp: 10.0, termSlope: 1.04, rv: 38.0 }),
  row({ ticker: "OKLO", kind: "stock", last: 61.3, change1wPct: -14.6, rr25: -3.2, rr25Pct: 11, rr25Chg1d: -2.4, rr25Z1d: -2.8, rr25Chg1w: -4.1, rr25Z1w: -2.2, rr10: -5.5, rr10Pct: 8, iv30: 98.0, ivRank: 71, vrp: 7.0, termSlope: 0.88, rv: 91.0 }),
  row({ ticker: "ADBE", kind: "stock", last: 349.0, change1wPct: 2.2, earnings: "2026-12-10", expiry: "2026-12-18", historyDays: 64, rr25: 2.4, rr25Pct: 97, rr25Chg1d: 0.4, rr25Z1d: 0.9, rr25Chg1w: 0.8, rr25Z1w: 1.1, rr10: 6.1, rr10Pct: 92, iv30: 42.0, ivRank: 66, vrp: 15.0, termSlope: 0.86, rv: 27.0 }),
  row({ ticker: "NVDA", kind: "stock", last: 181.6, change1wPct: 3.5, earnings: "2027-02-24", rr25: 0.9, rr25Pct: 18, rr25Chg1d: -0.2, rr25Z1d: -0.4, rr25Chg1w: -0.6, rr25Z1w: -0.8, rr10: 2.8, rr10Pct: 21, iv30: 38.4, ivRank: 22, vrp: 4.0, termSlope: 1.06, rv: 34.0 }),
  row({ ticker: "JPM", kind: "stock", last: 312.5, change1wPct: 0.6, earnings: "2027-01-13", rr25: 3.3, rr25Pct: 88, rr25Chg1d: 0.2, rr25Z1d: 0.4, rr25Chg1w: 0.5, rr25Z1w: 0.7, rr10: 7.7, rr10Pct: 90, iv30: 21.0, ivRank: 35, vrp: 3.5, termSlope: 1.02, rv: 17.5 }),
];
