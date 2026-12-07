// Unusual Whales fork: Skew scanner tests.
import { fireEvent, render, screen, within } from "@testing-library/react";
import { SkewScanner } from "../SkewScanner";
import { SKEW_DEMO_AS_OF, SKEW_DEMO_ROWS } from "@/components/skew/demoData";
import { skewNote, skewSetups } from "@/components/skew/rules";

const demo = (t: string) => SKEW_DEMO_ROWS.find((r) => r.ticker === t)!;

it("flags rare setups from the fields", () => {
  expect(skewSetups(demo("COIN"), SKEW_DEMO_AS_OF)).toEqual(["Skew 1Y high", "Skew shock", "Inverted term"]);
  expect(skewSetups(demo("PEP"), SKEW_DEMO_AS_OF)).toEqual(["Skew 1Y low", "Calls over puts", "Cheap vol at extreme"]);
  expect(skewSetups(demo("SPY"), SKEW_DEMO_AS_OF)).toEqual(["Wing bid"]);
  expect(skewSetups(demo("XOM"), SKEW_DEMO_AS_OF)).toEqual(["Skew 1Y low", "Skew shock", "Price/skew split", "Inverted term"]);
  // Short history: no 1-year extreme even at P97.
  expect(skewSetups(demo("ADBE"), SKEW_DEMO_AS_OF)).toEqual(["Earnings before expiry", "Inverted term"]);
});

it("writes a factual note", () => {
  const note = skewNote(demo("PEP"), SKEW_DEMO_AS_OF);
  expect(note).toBe("25-delta skew -0.4 pts is at P2 of 250 days; calls priced over puts by 0.4 pts; IV rank 12.");
  for (const r of SKEW_DEMO_ROWS) expect(skewNote(r, SKEW_DEMO_AS_OF)).not.toMatch(/bull|bear|buy|sell/i);
});

it("ranks rows by setups and filters by setup, universe and ticker", () => {
  render(<SkewScanner />);
  expect(screen.getByRole("note")).toHaveTextContent("Demo data");
  const firstRow = () => screen.getAllByRole("row")[1];
  expect(within(firstRow()).getByText(/^OKLO/)).toBeInTheDocument();

  fireEvent.click(within(screen.getByRole("region", { name: "Setup counts" })).getByRole("button", { name: /Calls over puts/ }));
  expect(screen.getAllByRole("row").slice(1).map((r) => r.querySelector("td")?.textContent?.split(" ")[0])).toEqual(["OKLO", "PEP", "GLD"]);

  fireEvent.click(screen.getByRole("button", { name: "ETFs & index" }));
  expect(screen.getAllByRole("row")).toHaveLength(2); // header + GLD
  fireEvent.click(screen.getByRole("button", { name: "Clear setups" }));
  fireEvent.change(screen.getByPlaceholderText("Filter ticker"), { target: { value: "sp" } });
  expect(screen.getAllByRole("row")).toHaveLength(2); // header + SPY
});

it("sorts by a column header", () => {
  render(<SkewScanner />);
  fireEvent.click(screen.getByRole("button", { name: /Skew P/ }));
  expect(screen.getAllByRole("row")[1].textContent).toMatch(/^COIN/);
  fireEvent.click(screen.getByRole("button", { name: /Skew P/ }));
  expect(screen.getAllByRole("row")[1].textContent).toMatch(/^PEP/);
});
