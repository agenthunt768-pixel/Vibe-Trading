// Unusual Whales fork: one sector's card on the Dashboard page.
import { useState } from "react";
import { Maximize2 } from "lucide-react";
import { ActivityTable } from "./ActivityTable";
import { EtfChange } from "./EtfChange";
import { HeadlineList } from "./HeadlineList";
import { companyNews } from "./news";
import { activityTags, type ActivityTag } from "./rules";
import { SectorDetailDialog } from "./SectorDetailDialog";
import { describeSector } from "./summary";
import { tickerNotes } from "./tickerNotes";
import type { SectorSnapshot } from "./types";

const CARD_ROWS = 6;

export function SectorCard({ snapshot, asOf, filter = [], demo = false }: {
  snapshot: SectorSnapshot;
  asOf: string;
  filter?: ActivityTag[];
  demo?: boolean;
}) {
  const [open, setOpen] = useState(false);
  const { sector, etf, etfChangePct, activity } = snapshot;
  const rows = filter.length ? activity.filter((row) => { const tags = activityTags(row, asOf); return filter.every((t) => tags.includes(t)); }) : activity;
  const news = companyNews(snapshot.headlines);
  const notes = tickerNotes(rows);
  return (
    <section aria-label={sector} className="flex flex-col rounded-lg border border-border bg-card p-4 shadow-sm">
      <header className="flex items-center justify-between gap-2">
        <h2 className="text-base font-semibold">{sector}</h2>
        <div className="flex items-center gap-2">
          <EtfChange etf={etf} pct={etfChangePct} />
          <button type="button" onClick={() => setOpen(true)} aria-label={`Open ${sector} details`} title="Open sector details"
            className="rounded p-1 text-muted-foreground hover:bg-muted hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary/40">
            <Maximize2 className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
      </header>
      <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{describeSector(snapshot)}</p>
      <div className="mt-3">
        {rows.length > 0
          ? <>
              <ActivityTable rows={rows.slice(0, CARD_ROWS)} asOf={asOf} highlight={filter} />
              {rows.length > CARD_ROWS && (
                <button type="button" onClick={() => setOpen(true)} className="mt-1 text-xs text-primary underline underline-offset-2">
                  {rows.length - CARD_ROWS} more trades in details
                </button>
              )}
            </>
          : <p className="text-xs text-muted-foreground">{filter.length ? "No trades match the selected tags." : "No unusual trades flagged."}</p>}
        {notes.length > 0 && (
          <div aria-label="Same-ticker note" className="mt-2 rounded-md bg-muted/40 px-2.5 py-1.5">
            <h3 className="text-[11px] font-medium text-muted-foreground">Several trades in one ticker{rows.length > CARD_ROWS ? " (all trades, not only the rows shown)" : ""}</h3>
            <ul className="mt-0.5 space-y-0.5 text-xs leading-relaxed tabular-nums">{notes.map((n) => <li key={n}>{n}</li>)}</ul>
          </div>
        )}
      </div>
      <div className="mt-3 border-t border-border/60 pt-2">
        <h3 className="mb-1 text-xs font-medium text-muted-foreground">Company news</h3>
        <HeadlineList items={news.slice(0, 2)} />
      </div>
      {open && <SectorDetailDialog snapshot={snapshot} asOf={asOf} demo={demo} onClose={() => setOpen(false)} />}
    </section>
  );
}
