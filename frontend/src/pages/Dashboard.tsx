// Unusual Whales fork: sector dashboard. One card per sector from demo data;
// live UW data and the scheduled refresh come later.
import { useState } from "react";
import { LayoutDashboard } from "lucide-react";
import { SectorCard } from "@/components/dashboard/SectorCard";
import { DEMO_AS_OF, DEMO_AS_OF_DATE, DEMO_NEWS_LINKS, DEMO_SECTORS } from "@/components/dashboard/demoData";
import { NewsLinksPanel } from "@/components/dashboard/NewsLinksPanel";
import { TAG_HELP, TAGS, type ActivityTag } from "@/components/dashboard/rules";

export function Dashboard() {
  const [filter, setFilter] = useState<ActivityTag[]>([]);
  const toggle = (tag: ActivityTag) => setFilter((f) => f.includes(tag) ? f.filter((t) => t !== tag) : [...f, tag]);
  return (
    <div className="mx-auto max-w-7xl space-y-4 p-6">
      <div className="flex flex-wrap items-center gap-2">
        <LayoutDashboard className="h-5 w-5 text-primary" aria-hidden="true" />
        <h1 className="text-xl font-semibold">Dashboard</h1>
        <span className="ms-auto text-xs text-muted-foreground">As of {DEMO_AS_OF}</span>
      </div>
      <div role="note" className="rounded-md border border-amber-300 bg-amber-50 px-3 py-2 text-sm text-amber-900 dark:border-amber-700 dark:bg-amber-950/40 dark:text-amber-200">
        <strong>Demo data.</strong> These numbers are made up to show the layout. They are not market data.
      </div>
      <NewsLinksPanel report={DEMO_NEWS_LINKS} demo />
      <div role="group" aria-label="Filter trades by tag" className="flex flex-wrap items-center gap-1.5">
        <span className="me-1 text-xs text-muted-foreground">Show trades tagged:</span>
        <button type="button" onClick={() => setFilter([])} aria-pressed={filter.length === 0}
          className={`rounded-full border px-2.5 py-0.5 text-xs ${filter.length === 0 ? "border-primary bg-primary text-primary-foreground" : "border-border hover:bg-muted"}`}>All</button>
        {TAGS.map((tag) => (
          <button key={tag} type="button" onClick={() => toggle(tag)} aria-pressed={filter.includes(tag)} title={TAG_HELP[tag]}
            className={`rounded-full border px-2.5 py-0.5 text-xs ${filter.includes(tag) ? "border-primary bg-primary text-primary-foreground" : "border-border hover:bg-muted"}`}>{tag}</button>
        ))}
        {filter.length > 1 && <span className="ms-1 text-xs text-muted-foreground">Rows must match every selected tag.</span>}
      </div>
      <div className="grid gap-4 lg:grid-cols-2 2xl:grid-cols-3">
        {DEMO_SECTORS.map((snapshot) => <SectorCard key={snapshot.sector} snapshot={snapshot} asOf={DEMO_AS_OF_DATE} filter={filter} demo />)}
      </div>
    </div>
  );
}
