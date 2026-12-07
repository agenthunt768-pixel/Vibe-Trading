// Unusual Whales fork: Skew scanner. Ranks tickers by rare skew setups
// (1-year skew extremes, skew shocks, calls priced over puts, price/skew
// splits, wing bids...). Demo data for now; facts only, no direction calls.
import { useMemo, useState } from "react";
import { ArrowDown, ArrowUp, Search, Waves } from "lucide-react";
import { SKEW_DEMO_AS_OF, SKEW_DEMO_ROWS } from "@/components/skew/demoData";
import { SETUP_HELP, SETUPS, skewNote, skewSetups, type Setup } from "@/components/skew/rules";
import type { SkewRow } from "@/components/skew/types";

type Universe = "all" | "stock" | "etf";
type SortKey = "setups" | "ticker" | "rr25" | "rr25Pct" | "rr25Z1d" | "rr25Z1w" | "rr10Pct" | "ivRank" | "vrp" | "termSlope";

const COLUMNS: { key: SortKey; label: string; help: string }[] = [
  { key: "rr25", label: "Skew 25Δ", help: "Put IV minus call IV at 25 delta, vol points" },
  { key: "rr25Pct", label: "Skew P", help: "Percentile of 25-delta skew in its own last year" },
  { key: "rr25Z1d", label: "1d z", help: "1-day skew change in standard deviations" },
  { key: "rr25Z1w", label: "1w z", help: "1-week skew change in standard deviations" },
  { key: "rr10Pct", label: "Wing P", help: "Percentile of 10-delta skew in its own last year" },
  { key: "ivRank", label: "IV rank", help: "30-day IV rank, 1 year" },
  { key: "vrp", label: "VRP", help: "30-day IV minus realized vol, vol points" },
  { key: "termSlope", label: "180/30", help: "180-day IV divided by 30-day IV; below 1 is inverted" },
];

function Chip({ label, active, onClick, title }: { label: string; active: boolean; onClick: () => void; title?: string }) {
  return (
    <button type="button" onClick={onClick} aria-pressed={active} title={title}
      className={`rounded-full border px-2.5 py-0.5 text-xs ${active ? "border-primary bg-primary text-primary-foreground" : "border-border hover:bg-muted"}`}>{label}</button>
  );
}

const signed = (v: number, digits = 1) => `${v > 0 ? "+" : ""}${v.toFixed(digits)}`;

export function SkewScanner() {
  const asOf = SKEW_DEMO_AS_OF;
  const [universe, setUniverse] = useState<Universe>("all");
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<Setup[]>([]);
  const [sort, setSort] = useState<{ key: SortKey; desc: boolean }>({ key: "setups", desc: true });

  const rows = useMemo(() => SKEW_DEMO_ROWS.map((row) => ({ row, setups: skewSetups(row, asOf), note: skewNote(row, asOf) })), [asOf]);
  const counts = useMemo(() => SETUPS.map((s) => ({ setup: s, n: rows.filter((r) => r.setups.includes(s)).length })), [rows]);

  const shown = rows
    .filter(({ row }) => universe === "all" || row.kind === universe)
    .filter(({ row }) => !query || row.ticker.includes(query.trim().toUpperCase()))
    .filter(({ setups }) => filter.every((s) => setups.includes(s)))
    .sort((a, b) => {
      const value = (r: { row: SkewRow; setups: Setup[] }): number | string =>
        sort.key === "setups" ? r.setups.length * 100 + Math.abs(r.row.rr25Z1d)
          : sort.key === "ticker" ? r.row.ticker : r.row[sort.key];
      const va = value(a); const vb = value(b);
      const cmp = typeof va === "string" ? va.localeCompare(vb as string) : (va as number) - (vb as number);
      return sort.desc ? -cmp : cmp;
    });

  const toggle = (s: Setup) => setFilter((f) => f.includes(s) ? f.filter((x) => x !== s) : [...f, s]);
  const sortBy = (key: SortKey) => setSort((cur) => ({ key, desc: cur.key === key ? !cur.desc : key !== "ticker" }));
  const SortIcon = ({ k }: { k: SortKey }) => sort.key !== k ? null
    : sort.desc ? <ArrowDown className="inline h-3 w-3" aria-hidden="true" /> : <ArrowUp className="inline h-3 w-3" aria-hidden="true" />;

  return (
    <div className="mx-auto max-w-7xl space-y-4 p-6">
      <div className="flex flex-wrap items-center gap-2">
        <Waves className="h-5 w-5 text-primary" aria-hidden="true" />
        <h1 className="text-xl font-semibold">Skew scanner</h1>
        <span className="ms-auto text-xs text-muted-foreground">As of {asOf} close</span>
      </div>
      <div role="note" className="rounded-md border border-amber-300 bg-amber-50 px-3 py-2 text-sm text-amber-900 dark:border-amber-700 dark:bg-amber-950/40 dark:text-amber-200">
        <strong>Demo data.</strong> These numbers are made up to show the layout. They are not market data. Live skew comes in the next step.
      </div>

      <section aria-label="Setup counts" className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-5">
        {counts.map(({ setup, n }) => (
          <button key={setup} type="button" onClick={() => toggle(setup)} title={SETUP_HELP[setup]} aria-pressed={filter.includes(setup)}
            className={`rounded-lg border p-3 text-start ${filter.includes(setup) ? "border-primary bg-primary/5" : "border-border bg-card hover:bg-muted/40"}`}>
            <div className="text-xl font-semibold tabular-nums">{n}</div>
            <div className="text-xs text-muted-foreground">{setup}</div>
          </button>
        ))}
      </section>

      <div className="flex flex-wrap items-center gap-2">
        <div role="group" aria-label="Universe" className="flex gap-1">
          <Chip label="All" active={universe === "all"} onClick={() => setUniverse("all")} />
          <Chip label="Single names" active={universe === "stock"} onClick={() => setUniverse("stock")} />
          <Chip label="ETFs & index" active={universe === "etf"} onClick={() => setUniverse("etf")} />
        </div>
        <label className="relative">
          <span className="sr-only">Filter ticker</span>
          <Search className="pointer-events-none absolute start-2 top-1.5 h-3.5 w-3.5 text-muted-foreground" aria-hidden="true" />
          <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Filter ticker"
            className="w-40 rounded-md border border-border bg-background py-1 ps-7 pe-2 text-xs" />
        </label>
        {filter.length > 0 && <Chip label="Clear setups" active={false} onClick={() => setFilter([])} />}
        <span className="ms-auto text-xs text-muted-foreground">{shown.length} match</span>
      </div>

      <div className="overflow-x-auto rounded-lg border border-border">
        <table className="w-full text-xs">
          <thead className="whitespace-nowrap bg-muted/40 text-muted-foreground">
            <tr>
              <th className="px-3 py-2 text-start"><button type="button" onClick={() => sortBy("ticker")}>Ticker <SortIcon k="ticker" /></button></th>
              <th className="px-2 py-2 text-end">Last</th>
              <th className="px-2 py-2 text-end">1w %</th>
              <th className="px-2 py-2 text-start">Expiry</th>
              {COLUMNS.map((c) => (
                <th key={c.key} className="px-2 py-2 text-end" title={c.help}>
                  <button type="button" onClick={() => sortBy(c.key)}>{c.label} <SortIcon k={c.key} /></button>
                </th>
              ))}
              <th className="px-3 py-2 text-start"><button type="button" onClick={() => sortBy("setups")}>Setups <SortIcon k="setups" /></button></th>
            </tr>
          </thead>
          <tbody>
            {shown.map(({ row, setups, note }) => (
              <tr key={row.ticker} className="border-t border-border/60 align-top">
                <td className="whitespace-nowrap px-3 py-2 font-semibold">{row.ticker} <span className="ms-1 rounded border border-border px-1 text-[10px] font-normal text-muted-foreground">{row.kind === "etf" ? "ETF" : "STK"}</span></td>
                <td className="px-2 py-2 text-end tabular-nums">${row.last.toFixed(2)}</td>
                <td className="px-2 py-2 text-end tabular-nums">{signed(row.change1wPct)}%</td>
                <td className="whitespace-nowrap px-2 py-2 tabular-nums text-muted-foreground">{row.expiry.slice(5)}</td>
                <td className="px-2 py-2 text-end tabular-nums">{signed(row.rr25)}</td>
                <td className="px-2 py-2 text-end tabular-nums">P{Math.round(row.rr25Pct)}{row.historyDays < 120 && <span title={`Only ${row.historyDays} days of history`}>*</span>}</td>
                <td className="px-2 py-2 text-end tabular-nums">{signed(row.rr25Z1d)}</td>
                <td className="px-2 py-2 text-end tabular-nums">{signed(row.rr25Z1w)}</td>
                <td className="px-2 py-2 text-end tabular-nums">P{Math.round(row.rr10Pct)}</td>
                <td className="px-2 py-2 text-end tabular-nums">{Math.round(row.ivRank)}</td>
                <td className="px-2 py-2 text-end tabular-nums">{signed(row.vrp)}</td>
                <td className="px-2 py-2 text-end tabular-nums">{row.termSlope.toFixed(2)}</td>
                <td className="min-w-64 px-3 py-2">
                  <div className="flex flex-wrap gap-0.5">
                    {setups.map((s) => (
                      <span key={s} title={SETUP_HELP[s]}
                        className={`rounded border px-1 py-px text-[10px] leading-tight ${filter.includes(s) ? "border-primary bg-primary/10 text-primary" : "border-border bg-muted/50 text-muted-foreground"}`}>{s}</span>
                    ))}
                  </div>
                  {note && <p className="mt-1 text-[11px] leading-snug text-muted-foreground">{note}</p>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="text-[11px] text-muted-foreground">Skew is UW's risk reversal: put IV minus call IV at the same delta, from one monthly expiry per ticker. * Fewer than 120 days of history, so 1-year extremes are not flagged.</p>
    </div>
  );
}
