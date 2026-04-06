import { render, screen } from "@testing-library/svelte";
import NormalMode from "../../src/components/NormalMode.svelte";
import type { StoryConfig, Tweak } from "$lib/types.js";
import type { Card } from "$lib/types.js";

const sampleCards: Card[] = [
  { card_id: 1, word: "Haus", definition: "house", sentence: "", again_count: 3 },
];

const sampleTweaks: Tweak[] = [
  { label: "Shorter", prompt: "Make it shorter" },
  { label: "Funnier", prompt: "Make it funnier" },
];

const sampleConfig: StoryConfig = {
  card_view_mode: "compact",
  clickable_words: true,
  tts_configured: false,
  card_selection: {
    strategy: "most_fails",
    days_back: 0,
    suspended: "exclude",
    limit: 10,
    randomize_order: true,
  },
};

describe("NormalMode", () => {
  it("renders generate button", () => {
    render(NormalMode, {
      props: {
        cards: sampleCards,
        tweaks: sampleTweaks,
        config: sampleConfig,
        getVisibleCardIds: () => [1],
      },
    });
    expect(screen.getByText("Generate Story")).toBeInTheDocument();
  });

  it("generate button is enabled when cards present", () => {
    render(NormalMode, {
      props: {
        cards: sampleCards,
        tweaks: sampleTweaks,
        config: sampleConfig,
        getVisibleCardIds: () => [1],
      },
    });
    const btn = screen.getByText("Generate Story") as HTMLButtonElement;
    expect(btn.disabled).toBe(false);
  });

  it("generate button is disabled when no cards are visible", () => {
    render(NormalMode, {
      props: {
        cards: [],
        tweaks: sampleTweaks,
        config: sampleConfig,
        getVisibleCardIds: () => [],
      },
    });
    const btn = screen.getByText("Generate Story") as HTMLButtonElement;
    expect(btn.disabled).toBe(true);
  });

  it("exposes a stable selector for the generate button", () => {
    const { container } = render(NormalMode, {
      props: {
        cards: sampleCards,
        tweaks: sampleTweaks,
        config: sampleConfig,
        getVisibleCardIds: () => [1],
      },
    });

    expect(container.querySelector("[data-generate-story]")).toBeInTheDocument();
  });

  it("does not show tweak buttons before story is generated", () => {
    render(NormalMode, {
      props: {
        cards: sampleCards,
        tweaks: sampleTweaks,
        config: sampleConfig,
        getVisibleCardIds: () => [1],
      },
    });
    expect(screen.queryByText("Shorter")).not.toBeInTheDocument();
  });
});
