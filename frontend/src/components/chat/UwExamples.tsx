// Unusual Whales fork: clickable UW prompt cards on the welcome screen.
// English-only and kept in this one file so upstream i18n merges stay clean.
// Each prompt names the UW tool, which keeps smaller models on the UW path.
import { useState } from "react";
import { ArrowUpRight, ChevronDown } from "lucide-react";

interface UwPrompt {
  group: string;
  title: string;
  prompt: string;
}

export const UW_PROMPTS: UwPrompt[] = [
  {
    group: "Options flow",
    title: "Bullish options-volume ramp",
    prompt:
      "Using Unusual Whales get_stock_screener (common stocks, min_marketcap 1,000,000,000), find tickers where today's option volume > 7-day avg > 30-day avg, 30-day avg option volume > 5,000, call_volume > put_volume and call_volume_ask_side > call_volume_bid_side. Rank by dir_delta, top 10. For the top 5, confirm with get_ticker_ohlc_latest_or_date over the last 10 trading days and say which fail.",
  },
  {
    group: "Options flow",
    title: "Bearish flow: put buying or call selling",
    prompt:
      "Using Unusual Whales get_stock_screener (common stocks, min_marketcap 1,000,000,000), find tickers with option volume today > 7-day avg > 30-day avg and dir_delta < 0, confirmed by put buying (put ask > put bid) or call selling (call bid > call ask). Label each A, B or A+B, top 10, and flag earnings in the next 2 weeks.",
  },
  {
    group: "Options flow",
    title: "Call sweeps over $1M today",
    prompt:
      "Using Unusual Whales get_flow_alerts (sweeps, calls only), show today's call sweeps with premium over $1M: ticker, strike, expiry, size, ask/bid side and premium. Top 15, and group repeat hits on the same ticker.",
  },
  {
    group: "Positioning",
    title: "Gamma squeeze setups",
    prompt:
      "Using Unusual Whales get_stock_screener (min_marketcap 1,000,000,000), find stocks with rising call volume (today > 7-day avg > 30-day avg), call_volume_ask_side > call_volume_bid_side and large negative dealer gamma. Top 10, then show get_gex_levels for the top 3.",
  },
  {
    group: "Options flow",
    title: "Biggest put buys today",
    prompt:
      "Using Unusual Whales get_flow_alerts, what are the biggest put buys today by premium (ask side), excluding ETFs and indices? Top 10 with strike, expiry, size and premium.",
  },
  {
    group: "Options flow",
    title: "Premium large vs open interest",
    prompt:
      "Using Unusual Whales get_flow_alerts, show today's trades where premium is large relative to the contract's open interest (volume above open interest), in stocks over $1B. Top 10, and say which look like new positions.",
  },
  {
    group: "Options flow",
    title: "Today's largest bearish trades",
    prompt:
      "Using Unusual Whales get_flow_alerts, show today's 10 largest bearish option trades (puts bought at the ask or calls sold at the bid) in stocks over $1B market cap. Group by ticker and say which look like hedges.",
  },
  {
    group: "Options flow",
    title: "Open interest building",
    prompt:
      "Using Unusual Whales get_open_interest_changes, show the contracts with the biggest open-interest build for 3 or more days in a row in stocks over $10B market cap, with strike, expiry and call/put.",
  },
  {
    group: "Positioning",
    title: "SPY gamma levels",
    prompt:
      "Using Unusual Whales get_gex_levels and get_greek_exposure_by_ticker, give me SPY's key gamma levels and whether dealers are long or short gamma.",
  },
  {
    group: "Positioning",
    title: "Market-wide sentiment",
    prompt:
      "Using Unusual Whales get_market_tide and get_market_sector_tide, summarise today's market-wide options sentiment and the most bullish and bearish sectors.",
  },
  {
    group: "Positioning",
    title: "One-ticker options picture",
    prompt:
      "For NVDA, use Unusual Whales get_ticker_ohlc_latest_or_date (last 10 trading days), get_open_interest_changes, get_greek_flow_by_ticker and get_dark_pool_trades. Say whether positioning is bullish, bearish or hedging, and why.",
  },
  {
    group: "Positioning",
    title: "Dealer positioning in TSLA",
    prompt:
      "For TSLA, use Unusual Whales get_gex_levels, get_greek_exposure_by_ticker and get_greek_flow_by_ticker to explain whether dealers are long or short gamma, the key gamma levels, and when intraday delta flow turned.",
  },
  {
    group: "Positioning",
    title: "SPY put/call vs last week",
    prompt:
      "Using Unusual Whales get_ticker_ohlc_latest_or_date for SPY (last 10 trading days), compare the latest session's put/call volume and put/call ratio with the same weekday last week and the 7-day average.",
  },
  {
    group: "Events",
    title: "NVDA flow into earnings",
    prompt:
      "For NVDA, use Unusual Whales get_upcoming_earnings for the report date, then get_flow_per_expiry and get_flow_alerts to summarise call vs put buying and which expiries straddle the report.",
  },
  {
    group: "Events",
    title: "Earnings with heavy flow",
    prompt:
      "Using Unusual Whales get_upcoming_earnings, list S&P 500 stocks reporting in the next 2 weeks with the biggest implied moves, and show whether calls or puts are being bought at the ask in each.",
  },
  {
    group: "Events",
    title: "Insiders and Congress",
    prompt:
      "Using Unusual Whales get_recent_congress_trades and get_insider_transactions, list notable buys in the last 30 days in stocks over $10B, and show any unusual options flow in the same names.",
  },
  {
    group: "Events",
    title: "Strong stocks with put selling",
    prompt:
      "Using Unusual Whales get_stock_screener and get_ticker_performances, find stocks over $1B with strong 1-month performance and unusual put selling (put volume at the bid above the ask). Top 10.",
  },
  {
    group: "Positioning",
    title: "Is flow confirming SPY's move?",
    prompt:
      "For SPY, use Unusual Whales get_ticker_ohlc_latest_or_date for the last 10 trading days. Compare daily call/put volume and ask/bid split with the close, and say whether large options flow is confirming or fading the price move.",
  },
  {
    group: "Events",
    title: "Dark pool prints",
    prompt:
      "Using Unusual Whales get_dark_pool_trades, show today's largest dark-pool prints in S&P 500 stocks and the price levels they cluster at.",
  },
  {
    group: "Test an idea",
    title: "Event study on a flow signal",
    prompt:
      "For ALAB, use Unusual Whales get_ticker_ohlc_latest_or_date for the last 250 trading days. Find days when put ask-side volume was over 2x its 20-day average, then run a quantlib event study on the next 5 and 20-day returns versus SPY.",
  },
  {
    group: "Test an idea",
    title: "S&P 500 momentum backtest",
    prompt:
      "Get the S&P 500 list with Unusual Whales get_stock_screener (is_sp500=true, limit 50, offset is a page number 0, 1, 2...). Then backtest a 3-month momentum strategy on the 100 largest by market cap, rebalanced monthly, from 2024-01-01 to 2025-11-28, against an equal-weight basket.",
  },
];

const FEATURED_COUNT = 4;

const CARD =
  "group flex w-full items-start justify-between gap-3 rounded-xl border border-border/70 bg-card/50 p-4 text-start transition-all hover:-translate-y-0.5 hover:border-primary/40 hover:bg-card hover:shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/40";

export function UwExamples({ onExample }: { onExample: (s: string) => void }) {
  const [showAll, setShowAll] = useState(false);
  const visible = showAll ? UW_PROMPTS : UW_PROMPTS.slice(0, FEATURED_COUNT);

  return (
    <section aria-labelledby="welcome-uw-heading" className="mt-8">
      <div className="mb-3 flex items-center justify-between gap-2">
        <h2
          id="welcome-uw-heading"
          className="text-xs font-semibold uppercase tracking-[0.16em] text-muted-foreground"
        >
          Unusual Whales · try asking
        </h2>
        <button
          type="button"
          aria-expanded={showAll}
          onClick={() => setShowAll((v) => !v)}
          className="flex items-center gap-1 rounded-full border border-border/70 px-3 py-1 text-xs text-muted-foreground transition-colors hover:border-primary/40 hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/40"
        >
          {showAll ? "Show fewer" : `All ${UW_PROMPTS.length} UW prompts`}
          <ChevronDown className={`h-3.5 w-3.5 transition-transform ${showAll ? "rotate-180" : ""}`} aria-hidden="true" />
        </button>
      </div>
      <ul className="grid grid-cols-[repeat(auto-fit,minmax(16rem,1fr))] gap-2">
        {visible.map((item) => (
          <li key={item.title} className="flex">
            <button type="button" onClick={() => onExample(item.prompt)} className={CARD}>
              <span className="flex flex-col">
                <span className="text-[11px] uppercase tracking-[0.14em] text-muted-foreground/70">{item.group}</span>
                <span className="mt-1.5 text-sm font-medium leading-6 transition-colors group-hover:text-primary">{item.title}</span>
              </span>
              <ArrowUpRight className="mt-1 h-4 w-4 shrink-0 text-muted-foreground/60" aria-hidden="true" />
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
