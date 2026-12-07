// Unusual Whales fork: tests for the same-ticker notes under each card.
import { describe, expect, it } from "vitest";
import { tickerNotes } from "../tickerNotes";
import type { UnusualActivity } from "../types";

const t = (over: Partial<UnusualActivity>): UnusualActivity => ({
  time: "10:00", ticker: "AMZN", optionType: "call", strike: 300, expiry: "2027-06-17", side: "bid",
  premium: 1_000_000, size: 100, volumeOiRatio: 0.2, spot: 230, ...over,
});

describe("tickerNotes", () => {
  it("summarises tickers with 2+ trades, biggest premium first", () => {
    const notes = tickerNotes([
      t({}), t({ premium: 500_000 }), t({ optionType: "put", strike: 230, expiry: "2026-09-17", side: "ask", premium: 1_200_000 }),
      t({ ticker: "META", strike: 750, premium: 400_000 }), t({ ticker: "META", strike: 770, side: "ask", premium: 300_000 }),
      t({ ticker: "IONQ", premium: 9_000_000 }), // single trade: no note
    ]);
    expect(notes).toEqual([
      "AMZN: 3 trades, $2.7M. 2 calls (strike 300), 1 put (strike 230). 1 at the ask, 2 at the bid; expiries 2026-09-17 to 2027-06-17. Same contract more than once: 300C 06-17 x2.",
      "META: 2 trades, $700K. 2 calls (strikes 750 to 770). 1 at the ask, 1 at the bid; all expire 2027-06-17.",
    ]);
  });

  it("caps the number of notes and returns none for single trades", () => {
    expect(tickerNotes([t({}), t({ ticker: "A" })])).toEqual([]);
    const many = ["A", "B", "C", "D"].flatMap((ticker) => [t({ ticker }), t({ ticker })]);
    expect(tickerNotes(many)).toHaveLength(3);
  });
});
