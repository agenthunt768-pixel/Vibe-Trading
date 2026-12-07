// Unusual Whales fork: sector dashboard. Shows the last live snapshot pulled
// with the Refresh button (no schedule yet), or demo data before the first one.
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { LayoutDashboard, RefreshCw, Sparkles } from "lucide-react";
import { SectorCard } from "@/components/dashboard/SectorCard";
import { DEMO_AS_OF, DEMO_AS_OF_DATE, DEMO_NEWS_LINKS, DEMO_SECTORS } from "@/components/dashboard/demoData";
import { NewsLinksPanel } from "@/components/dashboard/NewsLinksPanel";
import { buildNewsLinks } from "@/components/dashboard/newsLinks";
import { RefreshSteps } from "@/components/dashboard/RefreshSteps";
import { dashboardApi, type DashboardSnapshot, type RefreshRun } from "@/components/dashboard/liveApi";
import { TAG_HELP, TAGS, type ActivityTag } from "@/components/dashboard/rules";

const POLL_MS = 1000;
const NEWS_CLOSED_KEY = "uw-dashboard.news-closed";

function readNewsClosed(): boolean {
  try { return localStorage.getItem(NEWS_CLOSED_KEY) === "1"; } catch { return false; }
}

export function Dashboard() {
  const [filter, setFilter] = useState<ActivityTag[]>([]);
  const [snapshot, setSnapshot] = useState<DashboardSnapshot | null>(null);
  const [run, setRun] = useState<RefreshRun | null>(null);
  const [showSteps, setShowSteps] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [newsClosed, setNewsClosedState] = useState(readNewsClosed);
  const setNewsClosed = (closed: boolean) => {
    setNewsClosedState(closed);
    try { localStorage.setItem(NEWS_CLOSED_KEY, closed ? "1" : "0"); } catch { /* storage unavailable */ }
  };
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const toggle = (tag: ActivityTag) => setFilter((f) => f.includes(tag) ? f.filter((t) => t !== tag) : [...f, tag]);

  const loadSnapshot = useCallback(() => dashboardApi.snapshot().then(setSnapshot).catch(() => undefined), []);

  const poll = useCallback(() => {
    dashboardApi.refreshStatus().then((r) => {
      setRun(r);
      if (r.status === "running") timer.current = setTimeout(poll, POLL_MS);
      else void loadSnapshot();
    }).catch((e: unknown) => setError(e instanceof Error ? e.message : String(e)));
  }, [loadSnapshot]);

  useEffect(() => {
    void loadSnapshot();
    dashboardApi.refreshStatus().then((r) => {
      if (r.status === "running") { setRun(r); setShowSteps(true); timer.current = setTimeout(poll, POLL_MS); }
    }).catch(() => undefined);
    return () => { if (timer.current) clearTimeout(timer.current); };
  }, [loadSnapshot, poll]);

  const startRefresh = () => {
    setError(null);
    setShowSteps(true);
    dashboardApi.startRefresh().then((r) => { setRun(r); timer.current = setTimeout(poll, POLL_MS); })
      .catch((e: unknown) => setError(e instanceof Error ? e.message : String(e)));
  };

  const live = snapshot !== null;
  const sectors = live ? snapshot.sectors : DEMO_SECTORS;
  const asOfDate = live ? snapshot.asOfDate : DEMO_AS_OF_DATE;
  const running = run?.status === "running";
  const newsLinks = useMemo(() => snapshot ? buildNewsLinks(snapshot.sectors, snapshot.asOfDate, snapshot.asOf) : DEMO_NEWS_LINKS, [snapshot]);

  return (
    <div className="mx-auto max-w-7xl space-y-4 p-6">
      <div className="flex flex-wrap items-center gap-2">
        <LayoutDashboard className="h-5 w-5 text-primary" aria-hidden="true" />
        <h1 className="text-xl font-semibold">Dashboard</h1>
        <span className="ms-auto text-xs text-muted-foreground">{live ? `Updated ${snapshot.asOf}` : `As of ${DEMO_AS_OF}`}</span>
        <button type="button" onClick={startRefresh} disabled={running} title="Pull live data from Unusual Whales now"
          className="inline-flex items-center gap-1.5 rounded-md border border-border px-2.5 py-1 text-xs hover:bg-muted disabled:opacity-60">
          <RefreshCw className={`h-3.5 w-3.5 ${running ? "animate-spin" : ""}`} aria-hidden="true" />
          {running ? "Refreshing…" : "Refresh"}
        </button>
      </div>
      {error && <p role="alert" className="text-xs text-red-600">Refresh could not start: {error}</p>}
      {showSteps && run && <RefreshSteps run={run} onClose={() => setShowSteps(false)} />}
      {live ? (
        <div role="note" className="rounded-md border border-emerald-300 bg-emerald-50 px-3 py-2 text-sm text-emerald-900 dark:border-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-200">
          <strong>Live data</strong> from Unusual Whales: trades from the {snapshot.asOfDate} session (New York), pulled {snapshot.asOf}.
          {snapshot.failedSectors.length > 0 && <> Not loaded: {snapshot.failedSectors.join(", ")}.</>}
        </div>
      ) : (
        <div role="note" className="rounded-md border border-amber-300 bg-amber-50 px-3 py-2 text-sm text-amber-900 dark:border-amber-700 dark:bg-amber-950/40 dark:text-amber-200">
          <strong>Demo data.</strong> These numbers are made up to show the layout. They are not market data. Click Refresh to pull live data.
        </div>
      )}
      {newsClosed
        ? <button type="button" onClick={() => setNewsClosed(false)}
            className="inline-flex items-center gap-1.5 rounded-md border border-border px-2.5 py-1 text-xs text-muted-foreground hover:bg-muted hover:text-foreground">
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />Show news across sectors
          </button>
        : <NewsLinksPanel report={newsLinks} demo={!live} onClose={() => setNewsClosed(true)} />}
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
        {sectors.map((s) => <SectorCard key={s.sector} snapshot={s} asOf={asOfDate} filter={filter} demo={!live} />)}
      </div>
    </div>
  );
}
