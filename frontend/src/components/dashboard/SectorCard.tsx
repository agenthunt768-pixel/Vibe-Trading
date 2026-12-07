// Unusual Whales fork: one sector's card on the Dashboard page.
import { cn } from "@/lib/utils";
import { describeSector, formatUsd } from "./summary";
import type { SectorSnapshot } from "./types";

const SIDE_LABEL = { ask: "Ask", bid: "Bid", mid: "Mid" } as const;

export function SectorCard({ snapshot }: { snapshot: SectorSnapshot }) {
  const { sector, etf, etfChangePct, activity } = snapshot;
  return (
    <section aria-label={sector} className="flex flex-col rounded-lg border border-border bg-card p-4 shadow-sm">
      <header className="flex items-baseline justify-between gap-2">
        <h2 className="text-base font-semibold">{sector}</h2>
        <span className="text-xs tabular-nums text-muted-foreground">
          {etf} <span className={cn(etfChangePct >= 0 ? "text-emerald-600" : "text-red-600")}>{etfChangePct >= 0 ? "+" : ""}{etfChangePct.toFixed(1)}%</span>
        </span>
      </header>
      <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{describeSector(snapshot)}</p>
      {activity.length > 0 && (
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-xs tabular-nums">
            <thead className="text-muted-foreground">
              <tr className="border-b border-border/60 text-left">
                <th className="py-1 pr-2 font-medium">Time</th>
                <th className="py-1 pr-2 font-medium">Contract</th>
                <th className="py-1 pr-2 font-medium">Side</th>
                <th className="py-1 pr-2 text-right font-medium">Premium</th>
                <th className="py-1 pr-2 text-right font-medium">Size</th>
                <th className="py-1 text-right font-medium">Vol/OI</th>
              </tr>
            </thead>
            <tbody>
              {activity.map((row, i) => (
                <tr key={i} className="border-b border-border/30 last:border-0">
                  <td className="py-1 pr-2 text-muted-foreground">{row.time}</td>
                  <td className="py-1 pr-2 whitespace-nowrap">
                    <span className="font-medium">{row.ticker}</span> {row.strike}{row.optionType === "call" ? "C" : "P"} {row.expiry.slice(5)}
                  </td>
                  <td className="py-1 pr-2">{SIDE_LABEL[row.side]}</td>
                  <td className="py-1 pr-2 text-right">{formatUsd(row.premium)}</td>
                  <td className="py-1 pr-2 text-right">{row.size.toLocaleString("en-US")}</td>
                  <td className="py-1 text-right">{row.volumeOiRatio.toFixed(1)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
