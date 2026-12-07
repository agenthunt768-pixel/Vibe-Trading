// Unusual Whales fork: rules that tag an unusual trade. Facts only, no
// bullish/bearish wording. Thresholds live here so they are easy to tune.
import type { UnusualActivity } from "./types";

export const RULES = {
  otmPct: 5, // strike at least this % out of the money
  volOverOi: 1, // day volume above open interest
  blockPremium: 1_000_000, // single print at or above this premium
  repeatHits: 2, // flagged this many times today, or volume > OI this many sessions
  shortDatedDays: 14, // days to expiry
  ivJumpPts: 5, // intraday IV rise in vol points
};

export const TAGS = ["OTM", "Vol > OI", "Sweep", "Block", "Repeat", "Short-dated", "IV jump", "Event", "OI kept"] as const;
export type ActivityTag = typeof TAGS[number];

export const TAG_HELP: Record<ActivityTag, string> = {
  "OTM": `Strike ${RULES.otmPct}% or more out of the money`,
  "Vol > OI": "Day volume above existing open interest",
  "Sweep": "Order filled across several exchanges at once",
  "Block": `Single print of $${RULES.blockPremium / 1e6}M or more, not a sweep`,
  "Repeat": `UW RepeatedHits alert, same contract flagged ${RULES.repeatHits}+ times today, or volume > OI ${RULES.repeatHits}+ sessions running`,
  "Short-dated": `Expires within ${RULES.shortDatedDays} days`,
  "IV jump": `Implied volatility up ${RULES.ivJumpPts}+ points today`,
  "Event": "Expires after the next earnings or scheduled event",
  "OI kept": "Open interest rose the next session",
};

export function otmPct(row: UnusualActivity): number {
  const pct = row.optionType === "call" ? (row.strike / row.spot - 1) * 100 : (1 - row.strike / row.spot) * 100;
  return Math.round(pct * 10) / 10;
}

export function daysToExpiry(row: UnusualActivity, asOf: string): number {
  return Math.round((Date.parse(row.expiry) - Date.parse(asOf)) / 86_400_000);
}

export function activityTags(row: UnusualActivity, asOf: string): ActivityTag[] {
  const tags: ActivityTag[] = [];
  if (otmPct(row) >= RULES.otmPct) tags.push("OTM");
  if (row.volumeOiRatio > RULES.volOverOi) tags.push("Vol > OI");
  if (row.sweep) tags.push("Sweep");
  else if (row.premium >= RULES.blockPremium) tags.push("Block");
  if ((row.hitsToday ?? 0) >= RULES.repeatHits || (row.volOverOiDays ?? 0) >= RULES.repeatHits || row.rule?.startsWith("RepeatedHits")) tags.push("Repeat");
  if (daysToExpiry(row, asOf) <= RULES.shortDatedDays) tags.push("Short-dated");
  if ((row.ivChangePts ?? 0) >= RULES.ivJumpPts) tags.push("IV jump");
  if (row.eventDate && row.eventDate >= asOf && row.eventDate <= row.expiry) tags.push("Event");
  if ((row.nextDayOiChange ?? 0) > 0) tags.push("OI kept");
  return tags;
}
