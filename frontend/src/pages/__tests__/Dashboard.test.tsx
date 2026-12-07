// Unusual Whales fork: sector dashboard tests.
import { render, screen, within } from "@testing-library/react";
import { Dashboard } from "../Dashboard";
import { describeSector } from "@/components/dashboard/summary";
import { DEMO_SECTORS } from "@/components/dashboard/demoData";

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
