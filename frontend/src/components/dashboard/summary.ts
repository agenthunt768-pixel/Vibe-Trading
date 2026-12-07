// Unusual Whales fork: plain-fields sector description. States numbers only,
// with no bullish or bearish wording.
import type { SectorSnapshot } from "./types";

export function formatUsd(value: number): string {
  if (Math.abs(value) >= 1e9) return `$${(value / 1e9).toFixed(1)}B`;
  if (Math.abs(value) >= 1e6) return `$${(value / 1e6).toFixed(1)}M`;
  if (Math.abs(value) >= 1e3) return `$${(value / 1e3).toFixed(0)}K`;
  return `$${value.toFixed(0)}`;
}

export function describeSector(s: SectorSnapshot): string {
  const premium = `Options premium ${formatUsd(s.callPremium + s.putPremium)}: calls ${formatUsd(s.callPremium)}, puts ${formatUsd(s.putPremium)}.`;
  if (!s.activity.length) return `${premium} No unusual trades flagged.`;
  const counts = new Map<string, number>();
  for (const row of s.activity) counts.set(row.ticker, (counts.get(row.ticker) ?? 0) + 1);
  const [topTicker, topCount] = [...counts].sort((a, b) => b[1] - a[1])[0];
  const askSide = s.activity.filter((row) => row.side === "ask").length;
  const flagged = `${s.activity.length} unusual trades, ${askSide} at the ask, ${topCount} in ${topTicker}.`;
  return `${premium} ${flagged}`;
}
