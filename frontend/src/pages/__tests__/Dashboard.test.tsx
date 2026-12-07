// Unusual Whales fork: sector dashboard tests.
import { fireEvent, render, screen, within } from "@testing-library/react";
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
