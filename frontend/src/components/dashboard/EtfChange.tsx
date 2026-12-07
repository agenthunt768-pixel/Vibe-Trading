// Unusual Whales fork: sector ETF day change.
import { cn } from "@/lib/utils";

export function EtfChange({ etf, pct }: { etf: string; pct: number }) {
  return (
    <span className="text-xs tabular-nums text-muted-foreground">
      {etf} <span className={cn(pct >= 0 ? "text-emerald-600" : "text-red-600")}>{pct >= 0 ? "+" : ""}{pct.toFixed(1)}%</span>
    </span>
  );
}
