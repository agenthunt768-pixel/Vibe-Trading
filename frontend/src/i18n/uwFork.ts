// Unusual Whales fork: English strings for fork-only pages. Kept out of the
// locale JSON files so upstream merges stay clean; every language falls back
// to these English strings.
export const UW_FORK_EN = {
  layout: {
    dashboard: "Dashboard",
    skewScanner: "Skew scanner",
  },
  navigation: {
    descriptions: {
      dashboard: "See sector-by-sector market activity in one place.",
      skewScanner: "Find rare option skew setups: 1-year extremes, skew shocks, calls over puts.",
    },
    instructions: {
      dashboard: "This dashboard is being built step by step. Sector panels and a scheduled refresh will appear here.",
      skewScanner: "Click a setup tile to filter, or a column header to sort. Each row lists the rare setups it meets with the numbers behind them. Facts only, no direction calls.",
    },
  },
} as const;

type Tree = { [key: string]: string | Tree };

function merge(base: Tree, extra: Tree): Tree {
  const out: Tree = { ...base };
  for (const [key, value] of Object.entries(extra)) {
    const current = out[key];
    out[key] = typeof value === "object" && typeof current === "object" ? merge(current, value) : value;
  }
  return out;
}

/** A copy of the English resources with the fork's strings added. The
 * imported en.json object is left untouched (the locale parity test reads it). */
export function withUwFork<T extends object>(en: T): T & typeof UW_FORK_EN {
  return merge(en as unknown as Tree, UW_FORK_EN as unknown as Tree) as unknown as T & typeof UW_FORK_EN;
}
