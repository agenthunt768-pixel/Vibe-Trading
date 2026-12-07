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
}
