// Unusual Whales fork: made-up numbers for building the dashboard layout.
// Not market data. Replaced by live UW data in a later step.
import type { SectorSnapshot } from "./types";

export const DEMO_AS_OF = "2026-12-07 11:30 SGT";

export const DEMO_SECTORS: SectorSnapshot[] = [
  { sector: "Technology", etf: "XLK", etfChangePct: 0.8, callPremium: 412e6, putPremium: 236e6, activity: [
    { time: "10:02", ticker: "NVDA", optionType: "call", strike: 150, expiry: "2026-12-19", side: "ask", premium: 4.2e6, size: 6100, volumeOiRatio: 3.4 },
    { time: "10:41", ticker: "AMD", optionType: "call", strike: 140, expiry: "2027-01-16", side: "ask", premium: 1.9e6, size: 2800, volumeOiRatio: 2.1 },
    { time: "11:15", ticker: "NVDA", optionType: "put", strike: 135, expiry: "2026-12-12", side: "bid", premium: 1.1e6, size: 3500, volumeOiRatio: 1.8 },
    { time: "13:20", ticker: "MSFT", optionType: "call", strike: 460, expiry: "2027-03-19", side: "mid", premium: 2.6e6, size: 900, volumeOiRatio: 5.2 },
  ], headlines: [
    { createdAt: "2026-12-05T13:30:00Z", source: "Business Wire", headline: "Demo: NVIDIA to present at an investor conference next week", tickers: ["NVDA"] },
    { createdAt: "2026-12-04T21:05:00Z", source: "GlobeNewswire", headline: "Demo: AMD announces date of quarterly results call", tickers: ["AMD"] },
    { createdAt: "2026-12-04T11:00:00Z", source: "Blockchain News", headline: "Demo: NVDA Stock Price Prediction (filtered out)", tickers: ["NVDA"] },
  ] },
  { sector: "Communication Services", etf: "XLC", etfChangePct: -0.3, callPremium: 98e6, putPremium: 71e6, activity: [
    { time: "09:48", ticker: "META", optionType: "call", strike: 650, expiry: "2026-12-19", side: "ask", premium: 2.2e6, size: 750, volumeOiRatio: 2.9 },
    { time: "12:05", ticker: "GOOGL", optionType: "put", strike: 170, expiry: "2027-01-16", side: "ask", premium: 1.4e6, size: 2100, volumeOiRatio: 1.6 },
    { time: "14:30", ticker: "NFLX", optionType: "call", strike: 1000, expiry: "2027-02-20", side: "bid", premium: 0.8e6, size: 220, volumeOiRatio: 4.0 },
  ], headlines: [
    { createdAt: "2026-12-05T12:00:00Z", source: "PR Newswire", headline: "Demo: Meta Platforms declares quarterly dividend", tickers: ["META"] },
  ] },
  { sector: "Consumer Cyclical", etf: "XLY", etfChangePct: 0.4, callPremium: 145e6, putPremium: 102e6, activity: [
    { time: "10:10", ticker: "TSLA", optionType: "call", strike: 400, expiry: "2026-12-12", side: "ask", premium: 3.8e6, size: 4200, volumeOiRatio: 2.4 },
    { time: "11:52", ticker: "AMZN", optionType: "call", strike: 230, expiry: "2027-01-16", side: "ask", premium: 1.6e6, size: 1900, volumeOiRatio: 1.9 },
    { time: "15:01", ticker: "NKE", optionType: "put", strike: 70, expiry: "2026-12-19", side: "ask", premium: 0.6e6, size: 3100, volumeOiRatio: 6.3 },
  ], headlines: [
    { createdAt: "2026-12-05T14:10:00Z", source: "Business Wire", headline: "Demo: Tesla files monthly delivery update", tickers: ["TSLA"] },
    { createdAt: "2026-12-03T20:15:00Z", source: "Business Wire", headline: "Demo: Nike schedules quarterly earnings release", tickers: ["NKE"] },
  ] },
  { sector: "Consumer Defensive", etf: "XLP", etfChangePct: 0.1, callPremium: 31e6, putPremium: 27e6, activity: [
    { time: "10:30", ticker: "COST", optionType: "call", strike: 950, expiry: "2026-12-19", side: "mid", premium: 0.9e6, size: 180, volumeOiRatio: 2.2 },
    { time: "13:44", ticker: "WMT", optionType: "put", strike: 90, expiry: "2027-01-16", side: "ask", premium: 0.5e6, size: 2400, volumeOiRatio: 1.5 },
  ], headlines: [
    { createdAt: "2026-12-04T21:30:00Z", source: "GlobeNewswire", headline: "Demo: Costco reports November sales results", tickers: ["COST"] },
  ] },
  { sector: "Energy", etf: "XLE", etfChangePct: 1.6, callPremium: 64e6, putPremium: 22e6, activity: [
    { time: "09:55", ticker: "XOM", optionType: "call", strike: 125, expiry: "2027-01-16", side: "ask", premium: 1.7e6, size: 5200, volumeOiRatio: 4.8 },
    { time: "10:20", ticker: "CVX", optionType: "call", strike: 165, expiry: "2026-12-19", side: "ask", premium: 1.2e6, size: 3300, volumeOiRatio: 3.9 },
    { time: "11:05", ticker: "OXY", optionType: "call", strike: 50, expiry: "2027-02-20", side: "ask", premium: 0.7e6, size: 6800, volumeOiRatio: 7.1 },
    { time: "14:12", ticker: "XOM", optionType: "put", strike: 110, expiry: "2026-12-19", side: "bid", premium: 0.3e6, size: 1500, volumeOiRatio: 1.2 },
  ], headlines: [
    { createdAt: "2026-12-05T13:00:00Z", source: "Business Wire", headline: "Demo: ExxonMobil announces results of cash tender offers for senior notes", tickers: ["XOM"] },
    { createdAt: "2026-12-04T12:30:00Z", source: "Business Wire", headline: "Demo: Chevron sets capital budget for next year", tickers: ["CVX"] },
    { createdAt: "2026-12-03T10:17:00Z", source: "Blockchain News", headline: "Demo: ExxonMobil (XOM) Stock Price Prediction (filtered out)", tickers: ["XOM"] },
  ] },
  { sector: "Financial Services", etf: "XLF", etfChangePct: -0.2, callPremium: 88e6, putPremium: 93e6, activity: [
    { time: "10:15", ticker: "JPM", optionType: "put", strike: 240, expiry: "2026-12-19", side: "ask", premium: 1.3e6, size: 2600, volumeOiRatio: 2.7 },
    { time: "12:40", ticker: "GS", optionType: "call", strike: 600, expiry: "2027-01-16", side: "mid", premium: 0.9e6, size: 300, volumeOiRatio: 1.9 },
    { time: "15:20", ticker: "BAC", optionType: "call", strike: 47, expiry: "2027-03-19", side: "ask", premium: 0.6e6, size: 8800, volumeOiRatio: 3.3 },
  ], headlines: [
    { createdAt: "2026-12-05T11:45:00Z", source: "PR Newswire", headline: "Demo: JPMorgan Chase declares preferred stock dividends", tickers: ["JPM"] },
  ] },
  { sector: "Healthcare", etf: "XLV", etfChangePct: -0.6, callPremium: 57e6, putPremium: 61e6, activity: [
    { time: "10:05", ticker: "LLY", optionType: "call", strike: 850, expiry: "2026-12-19", side: "ask", premium: 2.0e6, size: 400, volumeOiRatio: 2.5 },
    { time: "11:30", ticker: "UNH", optionType: "put", strike: 500, expiry: "2027-01-16", side: "ask", premium: 1.5e6, size: 600, volumeOiRatio: 3.1 },
    { time: "13:58", ticker: "PFE", optionType: "call", strike: 27, expiry: "2027-06-17", side: "bid", premium: 0.4e6, size: 9500, volumeOiRatio: 1.4 },
  ], headlines: [
    { createdAt: "2026-12-05T12:20:00Z", source: "PR Newswire", headline: "Demo: Eli Lilly announces trial data presentation date", tickers: ["LLY"] },
  ] },
  { sector: "Industrials", etf: "XLI", etfChangePct: 0.3, callPremium: 49e6, putPremium: 35e6, activity: [
    { time: "10:50", ticker: "BA", optionType: "call", strike: 190, expiry: "2026-12-19", side: "ask", premium: 1.1e6, size: 2300, volumeOiRatio: 3.6 },
    { time: "14:05", ticker: "CAT", optionType: "put", strike: 380, expiry: "2027-01-16", side: "mid", premium: 0.6e6, size: 450, volumeOiRatio: 1.7 },
  ], headlines: [
    { createdAt: "2026-12-04T22:00:00Z", source: "PR Newswire", headline: "Demo: Boeing reports monthly orders and deliveries", tickers: ["BA"] },
  ] },
  { sector: "Basic Materials", etf: "XLB", etfChangePct: 0.5, callPremium: 18e6, putPremium: 11e6, activity: [
    { time: "11:22", ticker: "FCX", optionType: "call", strike: 48, expiry: "2027-01-16", side: "ask", premium: 0.5e6, size: 4100, volumeOiRatio: 5.4 },
    { time: "13:10", ticker: "NEM", optionType: "call", strike: 55, expiry: "2026-12-19", side: "ask", premium: 0.3e6, size: 2700, volumeOiRatio: 2.0 },
  ], headlines: [
    { createdAt: "2026-12-04T13:00:00Z", source: "Business Wire", headline: "Demo: Freeport-McMoRan declares quarterly dividend", tickers: ["FCX"] },
  ] },
  { sector: "Real Estate", etf: "XLRE", etfChangePct: -0.4, callPremium: 9e6, putPremium: 12e6, activity: [
    { time: "12:18", ticker: "PLD", optionType: "put", strike: 105, expiry: "2027-01-16", side: "ask", premium: 0.4e6, size: 1600, volumeOiRatio: 2.8 },
  ], headlines: [] },
  { sector: "Utilities", etf: "XLU", etfChangePct: 0.2, callPremium: 12e6, putPremium: 7e6, activity: [
    { time: "10:40", ticker: "NEE", optionType: "call", strike: 80, expiry: "2027-02-20", side: "ask", premium: 0.6e6, size: 3000, volumeOiRatio: 3.0 },
    { time: "14:48", ticker: "VST", optionType: "call", strike: 170, expiry: "2026-12-19", side: "mid", premium: 0.4e6, size: 800, volumeOiRatio: 2.3 },
  ], headlines: [
    { createdAt: "2026-12-05T13:15:00Z", source: "Business Wire", headline: "Demo: NextEra Energy schedules investor day", tickers: ["NEE"] },
  ] },
];
