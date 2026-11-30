// Unusual Whales fork
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { UW_PROMPTS, UwExamples } from "../UwExamples";

describe("UwExamples", () => {
  it("shows four UW prompts, expands to all, and fills the clicked prompt", async () => {
    const onExample = vi.fn();
    const user = userEvent.setup();
    render(<UwExamples onExample={onExample} />);

    const section = screen.getByRole("region", { name: /Unusual Whales/ });
    const cards = () => within(section).getAllByRole("listitem");
    expect(cards()).toHaveLength(4);

    await user.click(within(section).getByRole("button", { name: /All \d+ UW prompts/ }));
    expect(cards()).toHaveLength(UW_PROMPTS.length);

    await user.click(within(section).getByRole("button", { name: /SPY gamma levels/ }));
    expect(onExample).toHaveBeenCalledWith(expect.stringContaining("Unusual Whales get_gex_levels"));
  });

  it("names an Unusual Whales tool in every prompt", () => {
    for (const item of UW_PROMPTS) expect(item.prompt).toMatch(/Unusual Whales \w*get_|Unusual Whales get_/);
  });
});
