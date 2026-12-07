// Unusual Whales fork: sector dashboard tests.
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { vi } from "vitest";
import { Dashboard } from "../Dashboard";
import { describeSector } from "@/components/dashboard/summary";
import { DEMO_AS_OF_DATE, DEMO_SECTORS } from "@/components/dashboard/demoData";
import { activityTags } from "@/components/dashboard/rules";
import { dashboardApi } from "@/components/dashboard/liveApi";

vi.mock("@/components/dashboard/liveApi", () => ({
  dashboardApi: {
    snapshot: vi.fn(async () => null),
    startRefresh: vi.fn(),
    refreshStatus: vi.fn(async () => ({ id: null, status: "idle", steps: [] })),
  },
}));

it("shows one card per sector and labels the data as demo", () => {
  render(<Dashboard />);
  expect(screen.getByRole("note")).toHaveTextContent("Demo data");
  for (const s of DEMO_SECTORS) expect(screen.getByRole("region", { name: s.sector })).toBeInTheDocument();
  expect(DEMO_SECTORS).toHaveLength(11);
  const energy = screen.getByRole("region", { name: "Energy" });
  expect(within(energy).getAllByRole("row")).toHaveLength(1 + 4);
});

it("describes a sector with fields only", () => {
  const text = describeSector(DEMO_SECTORS.find((s) => s.sector === "Energy")!);
  expect(text).toBe("Options premium $86.0M: calls $64.0M, puts $22.0M. 4 unusual trades, 3 at the ask, 2 in XOM.");
  for (const s of DEMO_SECTORS) expect(describeSector(s)).not.toMatch(/bull|bear/i);
});

it("shows company news only and opens a sector popup", () => {
  render(<Dashboard />);
  const energy = screen.getByRole("region", { name: "Energy" });
  expect(within(energy).getByText(/ExxonMobil announces results of cash tender offers/)).toBeInTheDocument();
  expect(screen.queryByText(/Stock Price Prediction/)).not.toBeInTheDocument();
  fireEvent.click(within(energy).getByRole("button", { name: "Open Energy details" }));
  const dialog = screen.getByRole("dialog", { name: "Energy" });
  expect(within(dialog).getByText("Call share of premium")).toBeInTheDocument();
  expect(within(dialog).getByText("74%")).toBeInTheDocument();
  expect(within(dialog).getByText(/Chevron sets capital budget/)).toBeInTheDocument();
  expect(within(dialog).queryByText(/sentiment|positive|negative/i)).not.toBeInTheDocument();
  fireEvent.keyDown(document, { key: "Escape" });
  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
});

it("tags trades by rule and filters cards by tag", () => {
  const xom = DEMO_SECTORS.find((s) => s.sector === "Energy")!.activity[0];
  expect(activityTags(xom, DEMO_AS_OF_DATE)).toEqual(["OTM", "Vol > OI", "Sweep", "Repeat", "OI kept"]);
  render(<Dashboard />);
  const filters = screen.getByRole("group", { name: "Filter trades by tag" });
  fireEvent.click(within(filters).getByRole("button", { name: "Sweep" }));
  fireEvent.click(within(filters).getByRole("button", { name: "IV jump" }));
  const energy = screen.getByRole("region", { name: "Energy" });
  expect(within(energy).getAllByRole("row")).toHaveLength(1 + 1); // OXY only
  expect(within(energy).getByText("OXY")).toBeInTheDocument();
  expect(within(screen.getByRole("region", { name: "Utilities" })).getByText("No trades match the selected tags.")).toBeInTheDocument();
  fireEvent.click(within(filters).getByRole("button", { name: "All" }));
  expect(within(energy).getAllByRole("row")).toHaveLength(1 + 4);
});

it("shows ticker stats in the popup", () => {
  render(<Dashboard />);
  fireEvent.click(screen.getByRole("button", { name: "Open Energy details" }));
  const dialog = screen.getByRole("dialog", { name: "Energy" });
  expect(within(dialog).getByText("6.2x")).toBeInTheDocument(); // OXY 217000 / 35000
  expect(within(dialog).getAllByText("0.31 (0.74)").length).toBeGreaterThan(0);
});

it("shows the cross-sector news panel below the demo banner", () => {
  render(<Dashboard />);
  const panel = screen.getByRole("region", { name: "News across sectors" });
  expect(within(panel).getByText("Energy financing and spending plans")).toBeInTheDocument();
  expect(within(panel).getByText(/Demo ·/)).toBeInTheDocument();
  expect(panel.textContent).not.toMatch(/bullish|bearish/i);
  expect(screen.getByRole("note").compareDocumentPosition(panel) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
});


it("refreshes live data on click and shows the steps", async () => {
  const energy = { ...DEMO_SECTORS.find((s) => s.sector === "Energy")!, headlines: [] };
  const done = { id: "r1", status: "done", started_at: 1, finished_at: 3, error: null, steps: [
    { label: "Energy: unusual trades (flow alerts)", status: "done", detail: "12 alerts, showing 4", started_at: 1, ended_at: 2 },
  ] };
  vi.mocked(dashboardApi.startRefresh).mockResolvedValue({ ...done, status: "running", finished_at: null } as never);
  vi.mocked(dashboardApi.refreshStatus).mockResolvedValue(done as never);
  render(<Dashboard />);
  vi.mocked(dashboardApi.snapshot).mockResolvedValue({ asOf: "2026-12-07 19:00 SGT", asOfDate: "2026-12-04", generatedAt: "", sectors: [energy], failedSectors: [] });
  await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Refresh" })); });
  await waitFor(() => expect(screen.getByRole("region", { name: "Refresh steps" })).toBeInTheDocument(), { timeout: 3000 });
  expect(screen.getByText(/12 alerts, showing 4/)).toBeInTheDocument();
  await waitFor(() => expect(screen.getByRole("note")).toHaveTextContent("Live data"), { timeout: 3000 });
  expect(screen.getAllByRole("region").filter((r) => r.querySelector("h2")?.textContent === "Energy")).toHaveLength(1);
  expect(screen.queryByRole("region", { name: "Technology" })).not.toBeInTheDocument();
  const news = screen.getByRole("region", { name: "News across sectors" });
  expect(within(news).getByText(/From the last refresh · 2026-12-07 19:00 SGT/)).toBeInTheDocument();
  expect(within(news).getByText("No company news in the last refresh.")).toBeInTheDocument();
});

it("tags Repeat by our own hit count, not by the UW rule name", () => {
  const row = { ...DEMO_SECTORS[0].activity[1], volOverOiDays: undefined, rule: "RepeatedHits" };
  expect(activityTags({ ...row, hitsToday: 2 }, DEMO_AS_OF_DATE)).not.toContain("Repeat");
  expect(activityTags({ ...row, hitsToday: 3 }, DEMO_AS_OF_DATE)).toContain("Repeat");
});

it("closes the news panel and remembers it", () => {
  localStorage.removeItem("uw-dashboard.news-closed");
  const { unmount } = render(<Dashboard />);
  fireEvent.click(screen.getByRole("button", { name: "Close news across sectors" }));
  expect(screen.queryByRole("region", { name: "News across sectors" })).not.toBeInTheDocument();
  unmount();
  render(<Dashboard />);
  expect(screen.queryByRole("region", { name: "News across sectors" })).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Show news across sectors" }));
  expect(screen.getByRole("region", { name: "News across sectors" })).toBeInTheDocument();
  expect(localStorage.getItem("uw-dashboard.news-closed")).toBe("0");
});

it("adds a same-ticker note under the card table", () => {
  render(<Dashboard />);
  const energy = screen.getByRole("region", { name: "Energy" });
  const note = within(energy).getByLabelText("Same-ticker note");
  expect(note).toHaveTextContent(/^Several trades in one tickerXOM: 2 trades/);
  expect(note.textContent).not.toMatch(/bull|bear/i);
});
