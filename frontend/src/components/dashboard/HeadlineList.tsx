// Unusual Whales fork: company headlines (time, source, text, tickers; no sentiment).
import { formatNewsTime } from "./news";
import type { Headline } from "./types";

export function HeadlineList({ items }: { items: Headline[] }) {
  if (!items.length) return <p className="text-xs text-muted-foreground">No company news in the window.</p>;
  return (
    <ul className="space-y-1.5">
      {items.map((h, i) => (
        <li key={i} className="text-xs leading-snug">
          <span className="text-muted-foreground tabular-nums">{formatNewsTime(h.createdAt)} · {h.source}</span>
          <span className="block">{h.headline} <span className="text-muted-foreground">({h.tickers.join(", ")})</span></span>
        </li>
      ))}
    </ul>
  );
}
