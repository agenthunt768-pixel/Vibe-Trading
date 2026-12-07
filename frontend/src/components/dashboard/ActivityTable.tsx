// Unusual Whales fork: unusual-trades table shared by the sector card and popup.
import { formatUsd } from "./summary";
import type { UnusualActivity } from "./types";

const SIDE_LABEL = { ask: "Ask", bid: "Bid", mid: "Mid" } as const;

export function ActivityTable({ rows, detailed = false }: { rows: UnusualActivity[]; detailed?: boolean }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-xs tabular-nums">
        <thead className="text-muted-foreground">
          <tr className="border-b border-border/60 text-left">
            <th className="py-1 pr-2 font-medium">Time</th>
            <th className="py-1 pr-2 font-medium">Contract</th>
            {detailed && <th className="py-1 pr-2 font-medium">Type</th>}
            <th className="py-1 pr-2 font-medium">Side</th>
            <th className="py-1 pr-2 text-right font-medium">Premium</th>
            <th className="py-1 pr-2 text-right font-medium">Size</th>
            <th className="py-1 text-right font-medium">Vol/OI</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i} className="border-b border-border/30 last:border-0">
              <td className="py-1 pr-2 text-muted-foreground">{row.time}</td>
              <td className="py-1 pr-2 whitespace-nowrap">
                <span className="font-medium">{row.ticker}</span> {row.strike}{row.optionType === "call" ? "C" : "P"} {detailed ? row.expiry : row.expiry.slice(5)}
              </td>
              {detailed && <td className="py-1 pr-2">{row.optionType === "call" ? "Call" : "Put"}</td>}
              <td className="py-1 pr-2">{SIDE_LABEL[row.side]}</td>
              <td className="py-1 pr-2 text-right">{formatUsd(row.premium)}</td>
              <td className="py-1 pr-2 text-right">{row.size.toLocaleString("en-US")}</td>
              <td className="py-1 text-right">{row.volumeOiRatio.toFixed(1)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
