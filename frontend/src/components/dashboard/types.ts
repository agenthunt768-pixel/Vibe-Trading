// Unusual Whales fork: sector dashboard data shapes. Demo data and (later)
// live UW data both fill these, so the cards don't change when data goes live.

export type FlowSide = "ask" | "bid" | "mid";

export interface UnusualActivity {
  time: string; // HH:MM, US Eastern
  ticker: string;
  optionType: "call" | "put";
  strike: number;
  expiry: string; // YYYY-MM-DD
  side: FlowSide;
  premium: number; // USD
  size: number; // contracts
  volumeOiRatio: number; // day volume / open interest for the contract
  spot: number; // underlying price at the trade
  rule?: string; // UW flow alert rule, e.g. RepeatedHits (live data)
  sweep?: boolean; // UW flow alert: filled across several exchanges
  hitsToday?: number; // times this contract was flagged today
  volOverOiDays?: number; // consecutive sessions with volume > OI (UW oi-change)
  ivChangePts?: number; // intraday implied volatility change, vol points
  eventDate?: string; // next earnings / scheduled event, YYYY-MM-DD
  nextDayOiChange?: number; // OI change reported the next session (known a day later)
}

export interface TickerStats {
  optionsVolume: number;
  avgOptionsVolume30d: number;
  putCallRatio: number;
  avgPutCallRatio30d: number;
  darkPoolPremium: number; // USD of large off-exchange prints today
}

export interface Headline {
  createdAt: string; // ISO time from UW news (created_at)
  source: string;
  headline: string;
  tickers: string[];
}

export interface SectorSnapshot {
  sector: string;
  etf: string;
  etfChangePct: number;
  callPremium: number; // USD, sector total for the day
  putPremium: number; // USD, sector total for the day
  activity: UnusualActivity[];
  headlines: Headline[];
  tickerStats: Record<string, TickerStats>;
}
