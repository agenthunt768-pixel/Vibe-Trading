// Unusual Whales fork: tests for the live "News across sectors" builder.
import { describe, expect, it } from "vitest";
import { buildNewsLinks, newsTheme, OTHER_THEME } from "../newsLinks";
import type { SectorSnapshot, UnusualActivity } from "../types";

const trade = (over: Partial<UnusualActivity>): UnusualActivity => ({
  time: "10:00", ticker: "AMZN", optionType: "call", strike: 250, expiry: "2026-12-11", side: "ask",
  premium: 2_000_000, size: 1000, volumeOiRatio: 0.5, spot: 230, hitsToday: 1, ...over,
});

const sector = (name: string, over: Partial<SectorSnapshot>): SectorSnapshot => ({
  sector: name, etf: "X", etfChangePct: 0, callPremium: 0, putPremium: 0, activity: [], headlines: [], tickerStats: {}, ...over,
});

describe("newsTheme", () => {
  it("puts headlines in the first matching theme", () => {
    expect(newsTheme("Amazon.com Announces Pricing of $13 Billion Convertible Senior Notes")).toBe("Debt, notes and financing");
    expect(newsTheme("ExxonMobil: Results of Cash Tender Offers for 2030 Notes")).toBe("Debt, notes and financing");
    expect(newsTheme("Prologis Declares Quarterly Dividend")).toBe("Dividends, distributions and buybacks");
    expect(newsTheme("Cleveland-Cliffs Announces Planned Leadership Succession")).toBe("Leadership and board changes");
    expect(newsTheme("MPT Announces the Sale of Phoenix-Area Hospital Portfolio")).toBe("Deals, partnerships and asset sales");
    expect(newsTheme("Costco Wholesale Corporation Reports November Sales Results")).toBe("Results and sales updates");
    expect(newsTheme("American Tower to Present at UBS Global Media Conference")).toBe("Conferences and presentations");
    expect(newsTheme("Something unrelated happened")).toBe(OTHER_THEME);
  });
});

describe("buildNewsLinks", () => {
  const sectors = [
    sector("Consumer Cyclical", {
      activity: [
        trade({ strike: 260, premium: 3_000_000 }), // OTM, Block, Short-dated
        trade({ ticker: "AMZN", strike: 250, optionType: "put", side: "bid", expiry: "2027-06-18", premium: 500_000, spot: 230 }), // no tags
      ],
      headlines: [
        { createdAt: "2026-12-02T21:00:00Z", source: "Business Wire", headline: "Amazon.com Announces Pricing of Convertible Senior Notes", tickers: ["AMZN"] },
        { createdAt: "2026-12-03T13:00:00Z", source: "Business Wire", headline: "3M expands its collaboration with AWS", tickers: ["MMM", "AMZN"] },
      ],
    }),
    sector("Industrials", { activity: [trade({ ticker: "MMM", strike: 180, spot: 160, premium: 400_000, sweep: true })] }),
    sector("Real Estate", {
      headlines: [{ createdAt: "2026-12-02T20:00:00Z", source: "PR Newswire", headline: "Prologis Declares Quarterly Dividend", tickers: ["PLD"] }],
    }),
  ];
  const report = buildNewsLinks(sectors, "2026-12-04", "2026-12-07 19:00 SGT");

  it("links headlines to flagged trades in the same tickers, across sectors", () => {
    expect(report.generatedAt).toBe("2026-12-07 19:00 SGT");
    const deals = report.links.find((l) => l.theme === "Deals, partnerships and asset sales")!;
    expect(deals.sectors).toEqual(["Consumer Cyclical", "Industrials"]);
    expect(deals.trades).toEqual([
      "AMZN 260C 12-11, $3.0M at the ask (OTM, Block, Short-dated)",
      "MMM 180C 12-11, $400K at the ask (OTM, Sweep, Short-dated)",
    ]);
    expect(deals.summary).toContain("2 flagged trades in the same tickers: 2 calls, 0 puts; 2 at the ask, 0 at the bid.");
  });

  it("leaves out trades with no tags and keeps news without trades last", () => {
    const debt = report.links.find((l) => l.theme === "Debt, notes and financing")!;
    expect(debt.trades).toHaveLength(1);
    expect(debt.headlines[0]).toBe("AMZN: Amazon.com Announces Pricing of Convertible Senior Notes (Dec 2)");
    const last = report.links[report.links.length - 1];
    expect(last.theme).toBe("Dividends, distributions and buybacks");
    expect(last.trades).toEqual([]);
    expect(last.summary).toContain("No flagged trades in these tickers this session.");
    expect(JSON.stringify(report)).not.toMatch(/bullish|bearish/i);
  });
});
