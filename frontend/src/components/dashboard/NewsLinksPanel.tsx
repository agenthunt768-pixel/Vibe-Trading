// Unusual Whales fork: agent summary that links company news across sectors
// to the flagged trades on the dashboard. Facts only: what was announced and
// which flagged trades sit in the same tickers or themes. No bullish/bearish.
import { Sparkles } from "lucide-react";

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

export function NewsLinksPanel({ report, demo = false }: { report: NewsLinksReport; demo?: boolean }) {
  return (
    <section aria-label="News across sectors" className="rounded-lg border border-border bg-card p-4 shadow-sm">
      <header className="flex flex-wrap items-center gap-2">
        <Sparkles className="h-4 w-4 text-primary" aria-hidden="true" />
        <h2 className="text-base font-semibold">News across sectors</h2>
        <span className="ms-auto text-xs text-muted-foreground">Agent summary{demo ? " (demo)" : ""} · {report.generatedAt}</span>
      </header>
      <p className="mt-1 text-xs text-muted-foreground">Company news grouped by theme across sectors, next to the flagged trades in the same tickers. Facts only, no direction calls.</p>
      <div className="mt-3 grid gap-3 lg:grid-cols-3">
        {report.links.map((link) => (
          <article key={link.theme} className="rounded-md border border-border/60 bg-muted/20 p-3">
            <h3 className="text-sm font-medium">{link.theme}</h3>
            <p className="mt-0.5 text-[11px] text-muted-foreground">{link.sectors.join(" · ")}</p>
            <p className="mt-2 text-xs leading-relaxed">{link.summary}</p>
            <h4 className="mt-2 text-[11px] font-medium text-muted-foreground">News</h4>
            <ul className="mt-0.5 list-disc space-y-0.5 ps-4 text-xs">{link.headlines.map((h) => <li key={h}>{h}</li>)}</ul>
            <h4 className="mt-2 text-[11px] font-medium text-muted-foreground">Flagged trades</h4>
            <ul className="mt-0.5 list-disc space-y-0.5 ps-4 text-xs tabular-nums">{link.trades.map((t) => <li key={t}>{t}</li>)}</ul>
          </article>
        ))}
      </div>
    </section>
  );
}
