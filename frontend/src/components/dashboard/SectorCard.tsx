// Unusual Whales fork: one sector's card on the Dashboard page.
import { useState } from "react";
import { Maximize2 } from "lucide-react";
import { ActivityTable } from "./ActivityTable";
import { EtfChange } from "./EtfChange";
import { HeadlineList } from "./HeadlineList";
import { companyNews } from "./news";
import { SectorDetailDialog } from "./SectorDetailDialog";
import { describeSector } from "./summary";
import type { SectorSnapshot } from "./types";

export function SectorCard({ snapshot, demo = false }: { snapshot: SectorSnapshot; demo?: boolean }) {
  const [open, setOpen] = useState(false);
  const { sector, etf, etfChangePct, activity } = snapshot;
  const news = companyNews(snapshot.headlines);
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
      {activity.length > 0 && <div className="mt-3"><ActivityTable rows={activity} /></div>}
      <div className="mt-3 border-t border-border/60 pt-2">
        <h3 className="mb-1 text-xs font-medium text-muted-foreground">Company news</h3>
        <HeadlineList items={news.slice(0, 2)} />
      </div>
      {open && <SectorDetailDialog snapshot={snapshot} demo={demo} onClose={() => setOpen(false)} />}
    </section>
  );
}
