// Unusual Whales fork: live list of what the refresh is doing.
import { CheckCircle2, Loader2, XCircle } from "lucide-react";
import type { RefreshRun } from "./liveApi";

function seconds(start: number, end: number | null): string {
  return `${((end ?? Date.now() / 1000) - start).toFixed(1)}s`;
}

export function RefreshSteps({ run, onClose }: { run: RefreshRun; onClose?: () => void }) {
  const running = run.status === "running";
  const title = running ? "Refreshing live data" : run.status === "failed" ? "Refresh failed" : run.status === "partial" ? "Refresh finished with gaps" : "Refresh finished";
  return (
    <section aria-label="Refresh steps" className="rounded-lg border border-border bg-card p-4 shadow-sm">
      <header className="flex items-center gap-2">
        <h2 className="text-sm font-semibold">{title}</h2>
        {run.started_at && <span className="text-xs text-muted-foreground">{seconds(run.started_at, run.finished_at ?? null)}</span>}
        {!running && onClose && <button type="button" onClick={onClose} className="ms-auto text-xs text-muted-foreground underline underline-offset-2 hover:text-foreground">Hide steps</button>}
      </header>
      {run.error && <p className="mt-1 text-xs text-red-600">{run.error}{run.status === "failed" ? ". The last good data is still shown." : ""}</p>}
      <ol className="mt-2 max-h-64 space-y-0.5 overflow-y-auto text-xs">
        {run.steps.map((step, i) => (
          <li key={i} className="flex items-start gap-2">
            {step.status === "running" ? <Loader2 className="mt-0.5 h-3.5 w-3.5 shrink-0 animate-spin text-primary" aria-label="running" />
              : step.status === "done" ? <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600" aria-label="done" />
              : <XCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-red-600" aria-label="failed" />}
            <span>{step.label}</span>
            {step.detail && <span className="text-muted-foreground">· {step.detail}</span>}
            <span className="ms-auto tabular-nums text-muted-foreground">{seconds(step.started_at, step.ended_at)}</span>
          </li>
        ))}
      </ol>
    </section>
  );
}
