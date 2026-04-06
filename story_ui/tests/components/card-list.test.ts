import { render, screen } from "@testing-library/svelte";
import CardList from "../../src/components/CardList.svelte";
import type { Card } from "$lib/types.js";

const sampleCards: Card[] = [
  { card_id: 1, word: "Haus", definition: "house", sentence: "Das ist ein Haus.", again_count: 3 },
  { card_id: 2, word: "Baum", definition: "tree", sentence: "", again_count: 1 },
];

describe("CardList", () => {
  it("renders compact pills by default", () => {
    render(CardList, {
      props: { cards: sampleCards, viewMode: "compact", onremove: vi.fn(), onbrowse: vi.fn() },
    });
    expect(screen.getByTestId("card-tags")).toBeInTheDocument();
    expect(screen.getByText("Haus")).toBeInTheDocument();
    expect(screen.getByText("Baum")).toBeInTheDocument();
  });

  it("renders table in detailed mode", () => {
    render(CardList, {
      props: { cards: sampleCards, viewMode: "detailed", onremove: vi.fn(), onbrowse: vi.fn() },
    });
    expect(screen.getByTestId("card-table")).toBeInTheDocument();
    expect(screen.getByText("Word")).toBeInTheDocument();
    expect(screen.getByText("Definition")).toBeInTheDocument();
  });

  it("shows empty message when no cards", () => {
    render(CardList, {
      props: { cards: [], viewMode: "compact", onremove: vi.fn(), onbrowse: vi.fn() },
    });
    expect(
      screen.getByText("No cards match the current filters for this deck. Try increasing Days back or changing the filters."),
    ).toBeInTheDocument();
  });

  it("calls onremove when remove button clicked", async () => {
    const onremove = vi.fn();
    render(CardList, {
      props: { cards: sampleCards, viewMode: "compact", onremove, onbrowse: vi.fn() },
    });
    const removeButtons = screen.getAllByLabelText(/Remove/);
    removeButtons[0]?.click();
    expect(onremove).toHaveBeenCalledWith(1);
  });

  it("calls onbrowse when word clicked", async () => {
    const onbrowse = vi.fn();
    render(CardList, {
      props: { cards: sampleCards, viewMode: "compact", onremove: vi.fn(), onbrowse },
    });
    screen.getByText("Haus").click();
    expect(onbrowse).toHaveBeenCalledWith(1);
  });
});
