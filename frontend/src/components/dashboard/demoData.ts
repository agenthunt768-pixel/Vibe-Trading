// Unusual Whales fork: made-up numbers for building the dashboard layout.
// Not market data. Replaced by live UW data in a later step.
import type { NewsLinksReport } from "./NewsLinksPanel";
import type { SectorSnapshot } from "./types";

export const DEMO_AS_OF = "2026-12-07 11:30 SGT";
export const DEMO_AS_OF_DATE = "2026-12-07";

export const DEMO_SECTORS: SectorSnapshot[] = [
  { sector: "Technology", etf: "XLK", etfChangePct: 0.8, callPremium: 412e6, putPremium: 236e6, activity: [
    { time: "10:02", ticker: "NVDA", optionType: "call", strike: 150, expiry: "2026-12-19", side: "ask", premium: 4.2e6, size: 6100, volumeOiRatio: 3.4, spot: 142, sweep: true, hitsToday: 3, ivChangePts: 6.2 },
    { time: "10:41", ticker: "AMD", optionType: "call", strike: 140, expiry: "2027-01-16", side: "ask", premium: 1.9e6, size: 2800, volumeOiRatio: 2.1, spot: 128, volOverOiDays: 3, eventDate: "2027-01-13" },
    { time: "11:15", ticker: "NVDA", optionType: "put", strike: 135, expiry: "2026-12-12", side: "bid", premium: 1.1e6, size: 3500, volumeOiRatio: 1.8, spot: 142 },
    { time: "13:20", ticker: "MSFT", optionType: "call", strike: 460, expiry: "2027-03-19", side: "mid", premium: 2.6e6, size: 900, volumeOiRatio: 5.2, spot: 438, nextDayOiChange: 640 },
  ], headlines: [
    { createdAt: "2026-12-05T13:30:00Z", source: "Business Wire", headline: "Demo: NVIDIA to present at an investor conference next week", tickers: ["NVDA"] },
    { createdAt: "2026-12-04T21:05:00Z", source: "GlobeNewswire", headline: "Demo: AMD announces date of quarterly results call", tickers: ["AMD"] },
    { createdAt: "2026-12-04T11:00:00Z", source: "Blockchain News", headline: "Demo: NVDA Stock Price Prediction (filtered out)", tickers: ["NVDA"] },
  ], tickerStats: {
    NVDA: { optionsVolume: 672000, avgOptionsVolume30d: 420000, putCallRatio: 0.72, avgPutCallRatio30d: 0.52, darkPoolPremium: 80000000 },
    AMD: { optionsVolume: 216000, avgOptionsVolume30d: 180000, putCallRatio: 0.45, avgPutCallRatio30d: 0.45, darkPoolPremium: 0 },
    MSFT: { optionsVolume: 234000, avgOptionsVolume30d: 180000, putCallRatio: 0.46, avgPutCallRatio30d: 0.35, darkPoolPremium: 35000000 },
  } },
  { sector: "Communication Services", etf: "XLC", etfChangePct: -0.3, callPremium: 98e6, putPremium: 71e6, activity: [
    { time: "09:48", ticker: "META", optionType: "call", strike: 650, expiry: "2026-12-19", side: "ask", premium: 2.2e6, size: 750, volumeOiRatio: 2.9, spot: 612, sweep: true },
    { time: "12:05", ticker: "GOOGL", optionType: "put", strike: 170, expiry: "2027-01-16", side: "ask", premium: 1.4e6, size: 2100, volumeOiRatio: 1.6, spot: 176 },
    { time: "14:30", ticker: "NFLX", optionType: "call", strike: 1000, expiry: "2027-02-20", side: "bid", premium: 0.8e6, size: 220, volumeOiRatio: 4.0, spot: 905, ivChangePts: 5.5 },
  ], headlines: [
    { createdAt: "2026-12-05T12:00:00Z", source: "PR Newswire", headline: "Demo: Meta Platforms declares quarterly dividend", tickers: ["META"] },
  ], tickerStats: {
    META: { optionsVolume: 306000, avgOptionsVolume30d: 180000, putCallRatio: 0.5, avgPutCallRatio30d: 0.42, darkPoolPremium: 150000000 },
    GOOGL: { optionsVolume: 108000, avgOptionsVolume30d: 60000, putCallRatio: 0.86, avgPutCallRatio30d: 0.81, darkPoolPremium: 0 },
    NFLX: { optionsVolume: 251999, avgOptionsVolume30d: 180000, putCallRatio: 0.51, avgPutCallRatio30d: 0.49, darkPoolPremium: 80000000 },
  } },
  { sector: "Consumer Cyclical", etf: "XLY", etfChangePct: 0.4, callPremium: 145e6, putPremium: 102e6, activity: [
    { time: "10:10", ticker: "TSLA", optionType: "call", strike: 400, expiry: "2026-12-12", side: "ask", premium: 3.8e6, size: 4200, volumeOiRatio: 2.4, spot: 352, sweep: true, hitsToday: 4, ivChangePts: 7.8 },
    { time: "11:52", ticker: "AMZN", optionType: "call", strike: 230, expiry: "2027-01-16", side: "ask", premium: 1.6e6, size: 1900, volumeOiRatio: 1.9, spot: 214 },
    { time: "15:01", ticker: "NKE", optionType: "put", strike: 70, expiry: "2026-12-19", side: "ask", premium: 0.6e6, size: 3100, volumeOiRatio: 6.3, spot: 76, eventDate: "2026-12-18", ivChangePts: 9.1 },
  ], headlines: [
    { createdAt: "2026-12-05T14:10:00Z", source: "Business Wire", headline: "Demo: Tesla files monthly delivery update", tickers: ["TSLA"] },
    { createdAt: "2026-12-03T20:15:00Z", source: "Business Wire", headline: "Demo: Nike schedules quarterly earnings release", tickers: ["NKE"] },
  ], tickerStats: {
    TSLA: { optionsVolume: 378000, avgOptionsVolume30d: 180000, putCallRatio: 0.85, avgPutCallRatio30d: 0.94, darkPoolPremium: 0 },
    AMZN: { optionsVolume: 84000, avgOptionsVolume30d: 60000, putCallRatio: 0.55, avgPutCallRatio30d: 0.42, darkPoolPremium: 150000000 },
    NKE: { optionsVolume: 810000, avgOptionsVolume30d: 180000, putCallRatio: 1.45, avgPutCallRatio30d: 0.62, darkPoolPremium: 80000000 },
  } },
  { sector: "Consumer Defensive", etf: "XLP", etfChangePct: 0.1, callPremium: 31e6, putPremium: 27e6, activity: [
    { time: "10:30", ticker: "COST", optionType: "call", strike: 950, expiry: "2026-12-19", side: "mid", premium: 0.9e6, size: 180, volumeOiRatio: 2.2, spot: 930 },
    { time: "13:44", ticker: "WMT", optionType: "put", strike: 90, expiry: "2027-01-16", side: "ask", premium: 0.5e6, size: 2400, volumeOiRatio: 1.5, spot: 94 },
  ], headlines: [
    { createdAt: "2026-12-04T21:30:00Z", source: "GlobeNewswire", headline: "Demo: Costco reports November sales results", tickers: ["COST"] },
  ], tickerStats: {
    COST: { optionsVolume: 153000, avgOptionsVolume30d: 90000, putCallRatio: 0.77, avgPutCallRatio30d: 0.97, darkPoolPremium: 12000000 },
    WMT: { optionsVolume: 462000, avgOptionsVolume30d: 420000, putCallRatio: 0.54, avgPutCallRatio30d: 0.63, darkPoolPremium: 0 },
  } },
  { sector: "Energy", etf: "XLE", etfChangePct: 1.6, callPremium: 64e6, putPremium: 22e6, activity: [
    { time: "09:55", ticker: "XOM", optionType: "call", strike: 125, expiry: "2027-01-16", side: "ask", premium: 1.7e6, size: 5200, volumeOiRatio: 4.8, spot: 118, sweep: true, volOverOiDays: 3, nextDayOiChange: 4100 },
    { time: "10:20", ticker: "CVX", optionType: "call", strike: 165, expiry: "2026-12-19", side: "ask", premium: 1.2e6, size: 3300, volumeOiRatio: 3.9, spot: 154, hitsToday: 3 },
    { time: "11:05", ticker: "OXY", optionType: "call", strike: 50, expiry: "2027-02-20", side: "ask", premium: 0.7e6, size: 6800, volumeOiRatio: 7.1, spot: 46, sweep: true, volOverOiDays: 4, ivChangePts: 5.4 },
    { time: "14:12", ticker: "XOM", optionType: "put", strike: 110, expiry: "2026-12-19", side: "bid", premium: 0.3e6, size: 1500, volumeOiRatio: 1.2, spot: 118 },
  ], headlines: [
    { createdAt: "2026-12-05T13:00:00Z", source: "Business Wire", headline: "Demo: ExxonMobil announces results of cash tender offers for senior notes", tickers: ["XOM"] },
    { createdAt: "2026-12-04T12:30:00Z", source: "Business Wire", headline: "Demo: Chevron sets capital budget for next year", tickers: ["CVX"] },
    { createdAt: "2026-12-03T10:17:00Z", source: "Blockchain News", headline: "Demo: ExxonMobil (XOM) Stock Price Prediction (filtered out)", tickers: ["XOM"] },
  ], tickerStats: {
    XOM: { optionsVolume: 228000, avgOptionsVolume30d: 60000, putCallRatio: 0.31, avgPutCallRatio30d: 0.74, darkPoolPremium: 35000000 },
    CVX: { optionsVolume: 630000, avgOptionsVolume30d: 420000, putCallRatio: 0.46, avgPutCallRatio30d: 0.46, darkPoolPremium: 0 },
    OXY: { optionsVolume: 217000, avgOptionsVolume30d: 35000, putCallRatio: 0.31, avgPutCallRatio30d: 0.74, darkPoolPremium: 150000000 },
  } },
  { sector: "Financial Services", etf: "XLF", etfChangePct: -0.2, callPremium: 88e6, putPremium: 93e6, activity: [
    { time: "10:15", ticker: "JPM", optionType: "put", strike: 240, expiry: "2026-12-19", side: "ask", premium: 1.3e6, size: 2600, volumeOiRatio: 2.7, spot: 246, eventDate: "2027-01-14" },
    { time: "12:40", ticker: "GS", optionType: "call", strike: 600, expiry: "2027-01-16", side: "mid", premium: 0.9e6, size: 300, volumeOiRatio: 1.9, spot: 585 },
    { time: "15:20", ticker: "BAC", optionType: "call", strike: 47, expiry: "2027-03-19", side: "ask", premium: 0.6e6, size: 8800, volumeOiRatio: 3.3, spot: 45, volOverOiDays: 2 },
  ], headlines: [
    { createdAt: "2026-12-05T11:45:00Z", source: "PR Newswire", headline: "Demo: JPMorgan Chase declares preferred stock dividends", tickers: ["JPM"] },
  ], tickerStats: {
    JPM: { optionsVolume: 288000, avgOptionsVolume30d: 180000, putCallRatio: 0.86, avgPutCallRatio30d: 1.05, darkPoolPremium: 12000000 },
    GS: { optionsVolume: 672000, avgOptionsVolume30d: 420000, putCallRatio: 0.88, avgPutCallRatio30d: 0.92, darkPoolPremium: 35000000 },
    BAC: { optionsVolume: 306000, avgOptionsVolume30d: 180000, putCallRatio: 1.16, avgPutCallRatio30d: 1.14, darkPoolPremium: 150000000 },
  } },
  { sector: "Healthcare", etf: "XLV", etfChangePct: -0.6, callPremium: 57e6, putPremium: 61e6, activity: [
    { time: "10:05", ticker: "LLY", optionType: "call", strike: 850, expiry: "2026-12-19", side: "ask", premium: 2.0e6, size: 400, volumeOiRatio: 2.5, spot: 790 },
    { time: "11:30", ticker: "UNH", optionType: "put", strike: 500, expiry: "2027-01-16", side: "ask", premium: 1.5e6, size: 600, volumeOiRatio: 3.1, spot: 540, sweep: true },
    { time: "13:58", ticker: "PFE", optionType: "call", strike: 27, expiry: "2027-06-17", side: "bid", premium: 0.4e6, size: 9500, volumeOiRatio: 1.4, spot: 26 },
  ], headlines: [
    { createdAt: "2026-12-05T12:20:00Z", source: "PR Newswire", headline: "Demo: Eli Lilly announces trial data presentation date", tickers: ["LLY"] },
  ], tickerStats: {
    LLY: { optionsVolume: 162000, avgOptionsVolume30d: 180000, putCallRatio: 0.96, avgPutCallRatio30d: 1.04, darkPoolPremium: 150000000 },
    UNH: { optionsVolume: 94500, avgOptionsVolume30d: 35000, putCallRatio: 1.45, avgPutCallRatio30d: 0.62, darkPoolPremium: 12000000 },
    PFE: { optionsVolume: 324000, avgOptionsVolume30d: 180000, putCallRatio: 0.68, avgPutCallRatio30d: 0.73, darkPoolPremium: 35000000 },
  } },
  { sector: "Industrials", etf: "XLI", etfChangePct: 0.3, callPremium: 49e6, putPremium: 35e6, activity: [
    { time: "10:50", ticker: "BA", optionType: "call", strike: 190, expiry: "2026-12-19", side: "ask", premium: 1.1e6, size: 2300, volumeOiRatio: 3.6, spot: 172, hitsToday: 3, ivChangePts: 6.0 },
    { time: "14:05", ticker: "CAT", optionType: "put", strike: 380, expiry: "2027-01-16", side: "mid", premium: 0.6e6, size: 450, volumeOiRatio: 1.7, spot: 395 },
  ], headlines: [
    { createdAt: "2026-12-04T22:00:00Z", source: "PR Newswire", headline: "Demo: Boeing reports monthly orders and deliveries", tickers: ["BA"] },
  ], tickerStats: {
    BA: { optionsVolume: 558000, avgOptionsVolume30d: 180000, putCallRatio: 0.63, avgPutCallRatio30d: 0.72, darkPoolPremium: 35000000 },
    CAT: { optionsVolume: 162000, avgOptionsVolume30d: 90000, putCallRatio: 0.8, avgPutCallRatio30d: 0.64, darkPoolPremium: 35000000 },
  } },
  { sector: "Basic Materials", etf: "XLB", etfChangePct: 0.5, callPremium: 18e6, putPremium: 11e6, activity: [
    { time: "11:22", ticker: "FCX", optionType: "call", strike: 48, expiry: "2027-01-16", side: "ask", premium: 0.5e6, size: 4100, volumeOiRatio: 5.4, spot: 42, volOverOiDays: 3 },
    { time: "13:10", ticker: "NEM", optionType: "call", strike: 55, expiry: "2026-12-19", side: "ask", premium: 0.3e6, size: 2700, volumeOiRatio: 2.0, spot: 49 },
  ], headlines: [
    { createdAt: "2026-12-04T13:00:00Z", source: "Business Wire", headline: "Demo: Freeport-McMoRan declares quarterly dividend", tickers: ["FCX"] },
  ], tickerStats: {
    FCX: { optionsVolume: 300000, avgOptionsVolume30d: 60000, putCallRatio: 0.51, avgPutCallRatio30d: 0.49, darkPoolPremium: 80000000 },
    NEM: { optionsVolume: 672000, avgOptionsVolume30d: 420000, putCallRatio: 1.19, avgPutCallRatio30d: 1.32, darkPoolPremium: 35000000 },
  } },
  { sector: "Real Estate", etf: "XLRE", etfChangePct: -0.4, callPremium: 9e6, putPremium: 12e6, activity: [
    { time: "12:18", ticker: "PLD", optionType: "put", strike: 105, expiry: "2027-01-16", side: "ask", premium: 0.4e6, size: 1600, volumeOiRatio: 2.8, spot: 112, eventDate: "2027-01-15" },
  ], headlines: [], tickerStats: {
    PLD: { optionsVolume: 250000, avgOptionsVolume30d: 250000, putCallRatio: 1.45, avgPutCallRatio30d: 0.62, darkPoolPremium: 0 },
  } },
  { sector: "Utilities", etf: "XLU", etfChangePct: 0.2, callPremium: 12e6, putPremium: 7e6, activity: [
    { time: "10:40", ticker: "NEE", optionType: "call", strike: 80, expiry: "2027-02-20", side: "ask", premium: 0.6e6, size: 3000, volumeOiRatio: 3.0, spot: 74, nextDayOiChange: 1800 },
    { time: "14:48", ticker: "VST", optionType: "call", strike: 170, expiry: "2026-12-19", side: "mid", premium: 0.4e6, size: 800, volumeOiRatio: 2.3, spot: 152 },
  ], headlines: [
    { createdAt: "2026-12-05T13:15:00Z", source: "Business Wire", headline: "Demo: NextEra Energy schedules investor day", tickers: ["NEE"] },
  ], tickerStats: {
    NEE: { optionsVolume: 234000, avgOptionsVolume30d: 180000, putCallRatio: 0.87, avgPutCallRatio30d: 0.75, darkPoolPremium: 0 },
    VST: { optionsVolume: 325000, avgOptionsVolume30d: 250000, putCallRatio: 0.7, avgPutCallRatio30d: 0.73, darkPoolPremium: 0 },
  } },
];

export const DEMO_NEWS_LINKS: NewsLinksReport = {
  generatedAt: "2026-12-07 11:30 SGT",
  links: [
    {
      theme: "Energy financing and spending plans",
      sectors: ["Energy"],
      summary: "Two energy companies published financing and budget news on Dec 4 and 5. XOM, CVX and OXY all have call trades at the ask today; two are sweeps and XOM's OI rose the next session.",
      headlines: ["XOM: results of cash tender offers for senior notes (Dec 5)", "CVX: capital budget for next year (Dec 4)"],
      trades: ["XOM 125C 01-16 (Sweep, Repeat, OI kept)", "CVX 165C 12-19 (Block, Repeat)", "OXY 50C 02-20 (Sweep, Repeat, IV jump)"],
    },
    {
      theme: "Scheduled results and events before expiry",
      sectors: ["Technology", "Consumer Cyclical", "Real Estate"],
      summary: "Three flagged trades expire after the company's next earnings or event date. NKE reports Dec 18, inside its 12-19 put expiry, and that put's IV rose 9.1 points today.",
      headlines: ["AMD: date of quarterly results call (Dec 4)", "NKE: quarterly earnings release scheduled (Dec 3)"],
      trades: ["AMD 140C 01-16 (Event, Repeat)", "NKE 70P 12-19 (Event, IV jump)", "PLD 105P 01-16 (Event)"],
    },
    {
      theme: "Dividend and capital return announcements",
      sectors: ["Communication Services", "Financial Services", "Basic Materials"],
      summary: "META, JPM and FCX announced dividends this week. META and FCX also have call trades flagged today; JPM's flagged trade is a put.",
      headlines: ["META: quarterly dividend (Dec 5)", "JPM: preferred stock dividends (Dec 5)", "FCX: quarterly dividend (Dec 4)"],
      trades: ["META 650C 12-19 (Sweep, Short-dated)", "FCX 48C 01-16 (Repeat)", "JPM 240P 12-19 (Block, Short-dated)"],
    },
  ],
};
