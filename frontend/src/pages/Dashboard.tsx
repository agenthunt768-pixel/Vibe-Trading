// Unusual Whales fork: sector dashboard. Step 1 is the page and its nav entry;
// sector screeners and the scheduled refresh are added in later steps.
import { LayoutDashboard } from "lucide-react";

export function Dashboard() {
  return (
    <div className="mx-auto max-w-5xl space-y-4 p-6">
      <div className="flex items-center gap-2">
        <LayoutDashboard className="h-5 w-5 text-primary" aria-hidden="true" />
        <h1 className="text-xl font-semibold">Dashboard</h1>
      </div>
      <div className="rounded-lg border border-dashed border-border p-8 text-center text-sm text-muted-foreground">
        Sector-by-sector panels will appear here. Nothing is loaded yet.
      </div>
    </div>
  );
}
