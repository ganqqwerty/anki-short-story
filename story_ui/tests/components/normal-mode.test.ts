import { fireEvent, render, screen, waitFor } from "@testing-library/svelte";
import type { StoryConfig, Tweak } from "$lib/types.js";
import type { Card } from "$lib/types.js";
import { EXPECTED_TIME_TO_PRODUCE_ANNOTATED_STORY } from "$lib/annotated-mode-timer.js";

const { startAsyncOpMock } = vi.hoisted(() => ({
  startAsyncOpMock: vi.fn(),
}));

vi.mock("$lib/async-jobs.js", () => ({
  startAsyncOp: startAsyncOpMock,
}));

import NormalMode from "../../src/components/NormalMode.svelte";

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
  debug_mode: false,
  tts_configured: false,
  tts_auto_generate: true,
  card_selection: {
    strategy: "most_fails",
    days_back: 0,
    suspended: "exclude",
    limit: 10,
    randomize_order: true,
  },
};

const annotatedStoryResult = {
  story: "Annotated story",
  story_text: "Annotated story",
  story_data: { paragraphs: [] },
  annotated: true,
  conversation: [],
  truncated: false,
};

describe("NormalMode", () => {
  beforeEach(() => {
    startAsyncOpMock.mockReset();
    vi.useRealTimers();
  });

  it("renders generate button", () => {
    render(NormalMode, {
      props: {
        cards: sampleCards,
        tweaks: sampleTweaks,
        config: { ...sampleConfig, debug_mode: true },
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
        config: { ...sampleConfig, debug_mode: true },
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
        config: { ...sampleConfig, debug_mode: true },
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
        config: { ...sampleConfig, debug_mode: true },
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
        config: { ...sampleConfig, debug_mode: true },
        getVisibleCardIds: () => [1],
      },
    });
    expect(screen.queryByText("Shorter")).not.toBeInTheDocument();
  });

  it("renders the current final prompt on demand", async () => {
    startAsyncOpMock.mockResolvedValue({
      prompt: "Rendered final prompt",
      provider_urls: [],
      prompt_too_long: false,
      prompt_length: 21,
    });

    render(NormalMode, {
      props: {
        cards: sampleCards,
        tweaks: sampleTweaks,
        config: { ...sampleConfig, debug_mode: true },
        getVisibleCardIds: () => [1],
      },
    });

    await fireEvent.click(screen.getByRole("button", { name: "Render Final Prompt" }));

    await waitFor(() => {
      expect(startAsyncOpMock).toHaveBeenCalledWith(
        "regenerate_hobo_prompt",
        { card_ids: [1] },
      );
    });

    expect(screen.getByDisplayValue("Rendered final prompt")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Refresh Final Prompt" })).toBeInTheDocument();
  });

  it("disables the prompt render button when no cards are visible", () => {
    render(NormalMode, {
      props: {
        cards: [],
        tweaks: sampleTweaks,
        config: { ...sampleConfig, debug_mode: true },
        getVisibleCardIds: () => [],
      },
    });

    const button = screen.getByRole("button", { name: "Render Final Prompt" }) as HTMLButtonElement;
    expect(button.disabled).toBe(true);
  });

  it("hides debug controls when debug mode is disabled", () => {
    render(NormalMode, {
      props: {
        cards: sampleCards,
        tweaks: sampleTweaks,
        config: sampleConfig,
        getVisibleCardIds: () => [1],
      },
    });

    expect(screen.queryByRole("button", { name: "Render Final Prompt" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Show Raw LLM Answer" })).not.toBeInTheDocument();
  });

  it("renders raw LLM answer on demand in debug mode", async () => {
    startAsyncOpMock.mockResolvedValue({
      story: "Story text",
      conversation: [],
      truncated: false,
      raw_llm_answer: "{\"raw\":true}",
    });

    render(NormalMode, {
      props: {
        cards: sampleCards,
        tweaks: sampleTweaks,
        config: { ...sampleConfig, debug_mode: true },
        getVisibleCardIds: () => [1],
      },
    });

    await fireEvent.click(screen.getByRole("button", { name: "Generate Story" }));

    await waitFor(() => {
      expect(startAsyncOpMock).toHaveBeenCalledWith(
        "generate_story",
        { card_ids: [1] },
        expect.any(Function),
      );
    });

    const rawButton = await screen.findByRole("button", { name: "Show Raw LLM Answer" });
    await fireEvent.click(rawButton);

    expect(screen.getByDisplayValue("{\"raw\":true}")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Hide Raw LLM Answer" })).toBeInTheDocument();
  });

  it("shows a fake countdown while annotated story generation is running", async () => {
    vi.useFakeTimers();
    let resolveGeneration: ((value: unknown) => void) | undefined;
    startAsyncOpMock.mockImplementation(() => new Promise((resolve) => {
      resolveGeneration = resolve;
    }));

    render(NormalMode, {
      props: {
        cards: sampleCards,
        tweaks: sampleTweaks,
        config: { ...sampleConfig, annotated_mode: true },
        getVisibleCardIds: () => [1],
      },
    });

    await fireEvent.click(screen.getByRole("button", { name: "Generate Story" }));

    expect(screen.getByText("Expected time left: 1:00")).toBeInTheDocument();

    await vi.advanceTimersByTimeAsync(1_000);
    expect(screen.getByText("Expected time left: 0:59")).toBeInTheDocument();

    resolveGeneration?.(annotatedStoryResult);

    await waitFor(() => {
      expect(screen.queryByText(/Expected time left:/)).not.toBeInTheDocument();
    });
  });

  it("shows overdue annotated timer copy after the expected time elapses", async () => {
    vi.useFakeTimers();
    startAsyncOpMock.mockImplementation(() => new Promise(() => {}));

    render(NormalMode, {
      props: {
        cards: sampleCards,
        tweaks: sampleTweaks,
        config: { ...sampleConfig, annotated_mode: true },
        getVisibleCardIds: () => [1],
      },
    });

    await fireEvent.click(screen.getByRole("button", { name: "Generate Story" }));
    await vi.advanceTimersByTimeAsync(EXPECTED_TIME_TO_PRODUCE_ANNOTATED_STORY + 3_000);

    expect(screen.getByText("oh, I took longer than expected by 3 seconds")).toBeInTheDocument();
  });

  it("does not show the annotated countdown in plain mode", async () => {
    vi.useFakeTimers();
    startAsyncOpMock.mockImplementation(() => new Promise(() => {}));

    render(NormalMode, {
      props: {
        cards: sampleCards,
        tweaks: sampleTweaks,
        config: sampleConfig,
        getVisibleCardIds: () => [1],
      },
    });

    await fireEvent.click(screen.getByRole("button", { name: "Generate Story" }));

    expect(screen.queryByText(/Expected time left:/)).not.toBeInTheDocument();
    expect(screen.queryByText(/oh, I took longer than expected/)).not.toBeInTheDocument();
  });

  it("shows a fake countdown while annotated tweak is running", async () => {
    vi.useFakeTimers();
    let resolveTweak: ((value: unknown) => void) | undefined;
    startAsyncOpMock
      .mockResolvedValueOnce(annotatedStoryResult)
      .mockImplementationOnce(() => new Promise((resolve) => {
        resolveTweak = resolve;
      }));

    render(NormalMode, {
      props: {
        cards: sampleCards,
        tweaks: sampleTweaks,
        config: { ...sampleConfig, annotated_mode: true },
        getVisibleCardIds: () => [1],
      },
    });

    await fireEvent.click(screen.getByRole("button", { name: "Generate Story" }));
    await screen.findByRole("button", { name: "Shorter" });

    await fireEvent.click(screen.getByRole("button", { name: "Shorter" }));

    expect(screen.getByText("Expected time left: 1:00")).toBeInTheDocument();

    await vi.advanceTimersByTimeAsync(1_000);
    expect(screen.getByText("Expected time left: 0:59")).toBeInTheDocument();

    resolveTweak?.({
      ...annotatedStoryResult,
      conversation: [{ role: "assistant", content: "Refined" }],
    });

    await waitFor(() => {
      expect(screen.queryByText(/Expected time left:/)).not.toBeInTheDocument();
    });
  });

  it("shows overdue copy while annotated tweak exceeds the expected time", async () => {
    vi.useFakeTimers();
    startAsyncOpMock
      .mockResolvedValueOnce(annotatedStoryResult)
      .mockImplementationOnce(() => new Promise(() => {}));

    render(NormalMode, {
      props: {
        cards: sampleCards,
        tweaks: sampleTweaks,
        config: { ...sampleConfig, annotated_mode: true },
        getVisibleCardIds: () => [1],
      },
    });

    await fireEvent.click(screen.getByRole("button", { name: "Generate Story" }));
    await screen.findByRole("button", { name: "Shorter" });

    await fireEvent.click(screen.getByRole("button", { name: "Shorter" }));
    await vi.advanceTimersByTimeAsync(EXPECTED_TIME_TO_PRODUCE_ANNOTATED_STORY + 2_000);

    expect(screen.getByText("oh, I took longer than expected by 2 seconds")).toBeInTheDocument();
  });

  it("does not show the countdown while plain-mode tweak is running", async () => {
    vi.useFakeTimers();
    startAsyncOpMock
      .mockResolvedValueOnce({
        story: "Plain story",
        conversation: [{ role: "assistant", content: "Story" }],
        truncated: false,
      })
      .mockImplementationOnce(() => new Promise(() => {}));

    render(NormalMode, {
      props: {
        cards: sampleCards,
        tweaks: sampleTweaks,
        config: sampleConfig,
        getVisibleCardIds: () => [1],
      },
    });

    await fireEvent.click(screen.getByRole("button", { name: "Generate Story" }));
    await screen.findByRole("button", { name: "Shorter" });

    await fireEvent.click(screen.getByRole("button", { name: "Shorter" }));

    expect(screen.queryByText(/Expected time left:/)).not.toBeInTheDocument();
    expect(screen.queryByText(/oh, I took longer than expected/)).not.toBeInTheDocument();
  });
});
