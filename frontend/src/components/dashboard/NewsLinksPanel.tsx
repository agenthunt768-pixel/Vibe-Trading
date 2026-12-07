// Unusual Whales fork: links company news across sectors to the flagged
// trades on the dashboard. Live data is built by newsLinks.ts on each refresh.
// Facts only: what was announced and which flagged trades sit in the same
// tickers. No bullish/bearish.
import { Sparkles, X } from "lucide-react";

export interface NewsLink {
  theme: string;
  sectors: string[];
  summary: string;
  headlines: string[]; // "TICKER: headline"
  trades: string[]; // contract labels with tags, e.g. "XOM 125C 01-16 (Sweep, Repeat)"
}

export interface NewsLinksReport {
  generatedAt: string;
  links: NewsLink[];
}

export function NewsLinksPanel({ report, demo = false, onClose }: { report: NewsLinksReport; demo?: boolean; onClose?: () => void }) {
  return (
    <section aria-label="News across sectors" className="rounded-lg border border-border bg-card p-4 shadow-sm">
      <header className="flex flex-wrap items-center gap-2">
        <Sparkles className="h-4 w-4 text-primary" aria-hidden="true" />
        <h2 className="text-base font-semibold">News across sectors</h2>
        <span className="ms-auto text-xs text-muted-foreground">{demo ? "Demo" : "From the last refresh"} · {report.generatedAt}</span>
        {onClose && (
          <button type="button" onClick={onClose} aria-label="Close news across sectors" title="Close"
            className="rounded p-1 text-muted-foreground hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/40">
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        )}
      </header>
      <p className="mt-1 text-xs text-muted-foreground">Company news grouped by theme across sectors, next to the flagged trades (any tag) in the same tickers, biggest premium first. Facts only, no direction calls.</p>
      {report.links.length === 0 && <p className="mt-3 text-xs text-muted-foreground">No company news in the last refresh.</p>}
      <div className="mt-3 grid gap-3 lg:grid-cols-3">
        {report.links.map((link) => (
          <article key={link.theme} className="rounded-md border border-border/60 bg-muted/20 p-3">
            <h3 className="text-sm font-medium">{link.theme}</h3>
            <p className="mt-0.5 text-[11px] text-muted-foreground">{link.sectors.join(" · ")}</p>
            <p className="mt-2 text-xs leading-relaxed">{link.summary}</p>
            <h4 className="mt-2 text-[11px] font-medium text-muted-foreground">News</h4>
            <ul className="mt-0.5 list-disc space-y-0.5 ps-4 text-xs">{link.headlines.map((h) => <li key={h}>{h}</li>)}</ul>
            <h4 className="mt-2 text-[11px] font-medium text-muted-foreground">Flagged trades</h4>
            {link.trades.length > 0
              ? <ul className="mt-0.5 list-disc space-y-0.5 ps-4 text-xs tabular-nums">{link.trades.map((t) => <li key={t}>{t}</li>)}</ul>
              : <p className="mt-0.5 text-xs text-muted-foreground">None in these tickers this session.</p>}
          </article>
        ))}
      </div>
    </section>
  );
}
