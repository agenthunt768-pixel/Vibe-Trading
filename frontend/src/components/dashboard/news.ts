// Unusual Whales fork: which UW news headlines the dashboard shows.
// UW's /api/news/headlines mixes company news with "price prediction" posts;
// only wire and filing sources are kept, and the sentiment field is never shown.
import type { Headline } from "./types";

export const COMPANY_NEWS_SOURCES = ["Business Wire", "BusinessWire", "PR Newswire", "GlobeNewswire", "SEC Filings", "MarketNews"];

const PREDICTION = /price prediction|price target forecast/i;

export function companyNews(headlines: Headline[]): Headline[] {
  const allowed = new Set(COMPANY_NEWS_SOURCES.map((s) => s.toLowerCase()));
  return headlines
    .filter((h) => allowed.has(h.source.toLowerCase()) && !PREDICTION.test(h.headline))
    .sort((a, b) => b.createdAt.localeCompare(a.createdAt));
}

export function formatNewsTime(iso: string): string {
  return iso.slice(0, 16).replace("T", " ") + " UTC";
}
