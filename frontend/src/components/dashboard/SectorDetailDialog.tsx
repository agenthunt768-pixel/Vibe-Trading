// Unusual Whales fork: popup with the full picture for one sector.
import { useEffect, useRef } from "react";
import { createPortal } from "react-dom";
import { X } from "lucide-react";
import { ActivityTable } from "./ActivityTable";
import { HeadlineList } from "./HeadlineList";
import { companyNews } from "./news";
import { activityTags, TAG_HELP, TAGS } from "./rules";
import { EtfChange } from "./EtfChange";
import { describeSector, formatUsd } from "./summary";
import type { SectorSnapshot } from "./types";

interface TickerRow { ticker: string; trades: number; calls: number; puts: number; premium: number; atAsk: number }

export function tickerBreakdown(s: SectorSnapshot): TickerRow[] {
  const rows = new Map<string, TickerRow>();
  for (const a of s.activity) {
    const r = rows.get(a.ticker) ?? { ticker: a.ticker, trades: 0, calls: 0, puts: 0, premium: 0, atAsk: 0 };
    r.trades += 1;
    if (a.optionType === "call") r.calls += 1; else r.puts += 1;
    if (a.side === "ask") r.atAsk += 1;
    r.premium += a.premium;
    rows.set(a.ticker, r);
  }
  return [...rows.values()].sort((a, b) => b.premium - a.premium);
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-md border border-border/60 bg-muted/30 px-3 py-2">
      <div className="text-[11px] text-muted-foreground">{label}</div>
      <div className="text-base font-semibold tabular-nums">{value}</div>
    </div>
  );
}

export function SectorDetailDialog({ snapshot, asOf, demo, onClose }: { snapshot: SectorSnapshot; asOf: string; demo: boolean; onClose: () => void }) {
  const closeRef = useRef<HTMLButtonElement>(null);
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;
  useEffect(() => {
    const previous = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    closeRef.current?.focus();
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") { e.preventDefault(); onCloseRef.current(); } };
    document.addEventListener("keydown", onKey);
    return () => { document.removeEventListener("keydown", onKey); previous?.focus(); };
  }, []);

  const { sector, etf, etfChangePct, callPremium, putPremium, activity } = snapshot;
  const total = callPremium + putPremium;
  const callShare = total ? Math.round((callPremium / total) * 100) : 0;
  const atAsk = activity.filter((a) => a.side === "ask").length;
  const titleId = `sector-dialog-${sector.replace(/\W+/g, "-")}`;

  return createPortal(
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4" onMouseDown={(e) => { if (e.target === e.currentTarget) onClose(); }}>
      <div role="dialog" aria-modal="true" aria-labelledby={titleId}
        className="max-h-[90vh] w-full max-w-4xl overflow-y-auto rounded-lg border border-border bg-card p-5 shadow-xl">
        <header className="flex items-center justify-between gap-2">
          <h2 id={titleId} className="text-lg font-semibold">{sector}</h2>
          <div className="flex items-center gap-2">
            <EtfChange etf={etf} pct={etfChangePct} />
            <button ref={closeRef} type="button" onClick={onClose} aria-label="Close" className="rounded p-1 text-muted-foreground hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/40">
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        </header>
        {demo && <p className="mt-2 rounded border border-amber-300 bg-amber-50 px-2 py-1 text-xs text-amber-900 dark:border-amber-700 dark:bg-amber-950/40 dark:text-amber-200">Demo data. Not market data.</p>}
        <p className="mt-3 text-sm leading-relaxed">{describeSector(snapshot)}</p>

        <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
          <Stat label="Call premium" value={formatUsd(callPremium)} />
          <Stat label="Put premium" value={formatUsd(putPremium)} />
          <Stat label="Call share of premium" value={`${callShare}%`} />
          <Stat label="Unusual trades (at ask)" value={`${activity.length} (${atAsk})`} />
        </div>
        <div className="mt-2 flex h-2 overflow-hidden rounded-full bg-muted" aria-hidden="true">
          <div className="bg-emerald-500" style={{ width: `${callShare}%` }} />
          <div className="bg-red-500" style={{ width: `${100 - callShare}%` }} />
        </div>
        <p className="mt-1 text-[11px] text-muted-foreground">Calls (green) and puts (red) by premium.</p>

        <h3 className="mt-5 mb-1 text-sm font-medium">By ticker</h3>
        <table className="w-full text-xs tabular-nums">
          <thead className="text-muted-foreground">
            <tr className="border-b border-border/60 text-left">
              <th className="py-1 pr-2 font-medium">Ticker</th>
              <th className="py-1 pr-2 text-right font-medium">Trades</th>
              <th className="py-1 pr-2 text-right font-medium">Calls</th>
              <th className="py-1 pr-2 text-right font-medium">Puts</th>
              <th className="py-1 pr-2 text-right font-medium">At ask</th>
              <th className="py-1 pr-2 text-right font-medium">Premium</th>
              <th className="py-1 pr-2 text-right font-medium" title="Today's options volume vs 30-day average">Opt vol vs 30d</th>
              <th className="py-1 pr-2 text-right font-medium" title="Put/call volume ratio today (30-day average)">P/C (30d)</th>
              <th className="py-1 text-right font-medium" title="Large off-exchange stock prints today">Dark pool</th>
            </tr>
          </thead>
          <tbody>
            {tickerBreakdown(snapshot).map((r) => (
              <tr key={r.ticker} className="border-b border-border/30 last:border-0">
                <td className="py-1 pr-2 font-medium">{r.ticker}</td>
                <td className="py-1 pr-2 text-right">{r.trades}</td>
                <td className="py-1 pr-2 text-right">{r.calls}</td>
                <td className="py-1 pr-2 text-right">{r.puts}</td>
                <td className="py-1 pr-2 text-right">{r.atAsk}</td>
                <td className="py-1 pr-2 text-right">{formatUsd(r.premium)}</td>
                {(() => {
                  const st = snapshot.tickerStats[r.ticker];
                  if (!st) return <><td className="py-1 pr-2 text-right">-</td><td className="py-1 pr-2 text-right">-</td><td className="py-1 text-right">-</td></>;
                  return <>
                    <td className="py-1 pr-2 text-right">{(st.optionsVolume / st.avgOptionsVolume30d).toFixed(1)}x</td>
                    <td className="py-1 pr-2 text-right">{st.putCallRatio.toFixed(2)} ({st.avgPutCallRatio30d.toFixed(2)})</td>
                    <td className="py-1 text-right">{st.darkPoolPremium ? formatUsd(st.darkPoolPremium) : "-"}</td>
                  </>;
                })()}
              </tr>
            ))}
          </tbody>
        </table>

        <h3 className="mt-5 mb-1 text-sm font-medium">Unusual trades</h3>
        {activity.length ? <ActivityTable rows={activity} asOf={asOf} detailed /> : <p className="text-xs text-muted-foreground">No unusual trades flagged.</p>}
        {(() => {
          const used = TAGS.filter((t) => activity.some((row) => activityTags(row, asOf).includes(t)));
          if (!used.length) return null;
          return (
            <dl className="mt-2 grid gap-x-4 gap-y-0.5 text-[11px] text-muted-foreground sm:grid-cols-2">
              {used.map((t) => <div key={t}><dt className="inline font-medium text-foreground">{t}:</dt> <dd className="inline">{TAG_HELP[t]}</dd></div>)}
            </dl>
          );
        })()}

        <h3 className="mt-5 mb-1 text-sm font-medium">Company news</h3>
        <HeadlineList items={companyNews(snapshot.headlines)} />
        <p className="mt-2 text-[11px] text-muted-foreground">Wire and filing sources only. Price-prediction posts are left out.</p>
      </div>
    </div>,
    document.body,
  );
}
