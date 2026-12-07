// Unusual Whales fork: sector dashboard. Step 2 shows one card per sector
// from demo data; live UW data and the scheduled refresh come later.
import { LayoutDashboard } from "lucide-react";
import { SectorCard } from "@/components/dashboard/SectorCard";
import { DEMO_AS_OF, DEMO_SECTORS } from "@/components/dashboard/demoData";

export function Dashboard() {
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
      <div className="grid gap-4 lg:grid-cols-2 2xl:grid-cols-3">
        {DEMO_SECTORS.map((snapshot) => <SectorCard key={snapshot.sector} snapshot={snapshot} demo />)}
      </div>
    </div>
  );
}
