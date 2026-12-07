// Unusual Whales fork: unusual-trades table shared by the sector card and popup.
import { activityTags, daysToExpiry, otmPct, TAG_HELP, type ActivityTag } from "./rules";
import { formatUsd } from "./summary";
import type { UnusualActivity } from "./types";

const SIDE_LABEL = { ask: "Ask", bid: "Bid", mid: "Mid" } as const;

export function TagChip({ tag, active = false }: { tag: ActivityTag; active?: boolean }) {
  return (
    <span title={TAG_HELP[tag]}
      className={`inline-block rounded border px-1 py-px text-[10px] leading-tight ${active ? "border-primary bg-primary/10 text-primary" : "border-border bg-muted/50 text-muted-foreground"}`}>
      {tag}
    </span>
  );
}

export function ActivityTable({ rows, asOf, detailed = false, highlight = [] }: {
  rows: UnusualActivity[];
  asOf: string;
  detailed?: boolean;
  highlight?: ActivityTag[];
}) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-xs tabular-nums">
        <thead className="text-muted-foreground">
          <tr className="border-b border-border/60 text-left">
            <th className="py-1 pr-2 font-medium">Time</th>
            <th className="py-1 pr-2 font-medium">Contract</th>
            {detailed && <th className="py-1 pr-2 text-right font-medium">OTM %</th>}
            {detailed && <th className="py-1 pr-2 text-right font-medium">DTE</th>}
            <th className="py-1 pr-2 font-medium">Side</th>
            <th className="py-1 pr-2 text-right font-medium">Premium</th>
            <th className="py-1 pr-2 text-right font-medium">Size</th>
            <th className="py-1 text-right font-medium">Vol/OI</th>
            {detailed && <th className="py-1 ps-2 text-right font-medium" title="Alerts for this contract in the session">Hits</th>}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => {
            const tags = activityTags(row, asOf);
            return (
              <tr key={i} className="border-b border-border/30 align-top last:border-0">
                <td className="py-1 pr-2 text-muted-foreground">{row.time}</td>
                <td className="py-1 pr-2">
                  <div className="whitespace-nowrap">
                    <span className="font-medium">{row.ticker}</span> {row.strike}{row.optionType === "call" ? "C" : "P"} {detailed ? row.expiry : row.expiry.slice(5)}
                  </div>
                  {tags.length > 0 && (
                    <div className="mt-0.5 flex flex-wrap gap-0.5" aria-label="Tags">
                      {tags.map((tag) => <TagChip key={tag} tag={tag} active={highlight.includes(tag)} />)}
                    </div>
                  )}
                </td>
                {detailed && <td className="py-1 pr-2 text-right">{otmPct(row) > 0 ? `${otmPct(row).toFixed(1)}%` : "ITM"}</td>}
                {detailed && <td className="py-1 pr-2 text-right">{daysToExpiry(row, asOf)}</td>}
                <td className="py-1 pr-2">{SIDE_LABEL[row.side]}</td>
                <td className="py-1 pr-2 text-right">{formatUsd(row.premium)}</td>
                <td className="py-1 pr-2 text-right">{row.size.toLocaleString("en-US")}</td>
                <td className="py-1 text-right">{row.volumeOiRatio.toFixed(1)}</td>
                {detailed && <td className="py-1 ps-2 text-right">{row.hitsToday ?? "-"}</td>}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
