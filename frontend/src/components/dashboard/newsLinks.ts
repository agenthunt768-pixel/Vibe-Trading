// Unusual Whales fork: builds the "News across sectors" panel from a live
// snapshot. Each company headline is put in one theme by its wording, and
// every flagged trade (at least one tag) in the same tickers is listed next to
// it, from any sector. Rules, not a model: facts only, no direction calls.
import type { NewsLink, NewsLinksReport } from "./NewsLinksPanel";
import { activityTags } from "./rules";
import { formatUsd } from "./summary";
import type { Headline, SectorSnapshot, UnusualActivity } from "./types";

// First match wins, so the more specific themes come first.
export const NEWS_THEMES: { theme: string; pattern: RegExp }[] = [
  { theme: "Debt, notes and financing", pattern: /\b(notes?|bonds?|debt|tender offers?|convertible|credit facility|financing|refinanc\w*|offering)\b/i },
  { theme: "Dividends, distributions and buybacks", pattern: /\b(dividends?|distributions?|buybacks?|repurchases?)\b/i },
  { theme: "Leadership and board changes", pattern: /\b(ceo|cfo|chair(man|woman)?|succession|leadership|appoint\w*|names? .* (chief|president)|board)\b/i },
  { theme: "Deals, partnerships and asset sales", pattern: /\b(acqui\w+|merger|merge|divest\w*|sale of|sells?|buys?|purchase\w*|partnership|collaboration|memorandum|agreement|selected|contract|joins?)\b/i },
  { theme: "Results and sales updates", pattern: /\b(results?|earnings|revenue|sales|quarter(ly)?|guidance|outlook)\b/i },
  { theme: "Products and launches", pattern: /\b(launch\w*|unveil\w*|introduc\w*|approv\w*|fda|release[sd]?)\b/i },
  { theme: "Conferences and presentations", pattern: /\b(conference|present\w*|webcast|investor day)\b/i },
];
export const OTHER_THEME = "Other company news";
const MAX_HEADLINES = 6;
const MAX_TRADES = 8;

export function newsTheme(headline: string): string {
  return NEWS_THEMES.find((t) => t.pattern.test(headline))?.theme ?? OTHER_THEME;
}

function strikeText(strike: number): string {
  return Number.isInteger(strike) ? String(strike) : String(Math.round(strike * 100) / 100);
}

export function tradeLabel(row: UnusualActivity, asOf: string): string {
  const tags = activityTags(row, asOf);
  return `${row.ticker} ${strikeText(row.strike)}${row.optionType === "call" ? "C" : "P"} ${row.expiry.slice(5)}, ${formatUsd(row.premium)} at the ${row.side} (${tags.join(", ")})`;
}

function shortDate(iso: string): string {
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? iso.slice(0, 10) : d.toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
}

function plural(n: number, word: string, many = `${word}s`): string {
  return `${n} ${n === 1 ? word : many}`;
}

export function buildNewsLinks(sectors: SectorSnapshot[], asOf: string, generatedAt: string): NewsLinksReport {
  // Every flagged trade by ticker, with its sector.
  const flagged = new Map<string, { row: UnusualActivity; sector: string }[]>();
  for (const s of sectors) {
    for (const row of s.activity) {
      if (activityTags(row, asOf).length === 0) continue;
      const list = flagged.get(row.ticker) ?? [];
      list.push({ row, sector: s.sector });
      flagged.set(row.ticker, list);
    }
  }

  // Unique headlines grouped by theme, remembering the card they came from.
  const seen = new Set<string>();
  const groups = new Map<string, { headline: Headline; sector: string }[]>();
  for (const s of sectors) {
    for (const h of s.headlines) {
      const key = `${h.createdAt}|${h.headline}`;
      if (seen.has(key)) continue;
      seen.add(key);
      const theme = newsTheme(h.headline);
      const list = groups.get(theme) ?? [];
      list.push({ headline: h, sector: s.sector });
      groups.set(theme, list);
    }
  }

  const links: (NewsLink & { tradeCount: number })[] = [];
  for (const [theme, items] of groups) {
    items.sort((a, b) => b.headline.createdAt.localeCompare(a.headline.createdAt));
    const tickers = new Set(items.flatMap((i) => i.headline.tickers));
    const trades = [...tickers].flatMap((t) => flagged.get(t) ?? []).sort((a, b) => b.row.premium - a.row.premium);
    const sectorNames = [...new Set([...items.map((i) => i.sector), ...trades.map((t) => t.sector)])];
    const calls = trades.filter((t) => t.row.optionType === "call").length;
    const atAsk = trades.filter((t) => t.row.side === "ask").length;
    const atBid = trades.filter((t) => t.row.side === "bid").length;
    const beforeEvent = trades.filter((t) => activityTags(t.row, asOf).includes("Event")).length;
    const companies = new Set(items.map((i) => i.headline.tickers[0]));
    let summary = `${plural(items.length, "headline")} from ${plural(companies.size, "company", "companies")} in ${plural(sectorNames.length, "sector")}.`;
    if (trades.length === 0) {
      summary += " No flagged trades in these tickers this session.";
    } else {
      summary += ` ${plural(trades.length, "flagged trade")} in the same tickers: ${plural(calls, "call")}, ${plural(trades.length - calls, "put")}; ${atAsk} at the ask, ${atBid} at the bid. Premium ${formatUsd(trades.reduce((sum, t) => sum + t.row.premium, 0))}.`;
      if (beforeEvent > 0) summary += ` ${beforeEvent} expire${beforeEvent === 1 ? "s" : ""} after the company's next earnings date.`;
    }
    links.push({
      theme,
      sectors: sectorNames,
      summary,
      headlines: items.slice(0, MAX_HEADLINES).map((i) => `${i.headline.tickers.join(", ")}: ${i.headline.headline} (${shortDate(i.headline.createdAt)})`),
      trades: trades.slice(0, MAX_TRADES).map((t) => tradeLabel(t.row, asOf)),
      tradeCount: trades.length,
    });
  }

  // Themes with flagged trades first, then by number of headlines.
  links.sort((a, b) => b.tradeCount - a.tradeCount || b.headlines.length - a.headlines.length);
  return { generatedAt, links: links.map(({ tradeCount: _unused, ...link }) => link) };
}
