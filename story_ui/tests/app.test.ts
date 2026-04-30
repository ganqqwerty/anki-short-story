import { render, screen, waitFor } from "@testing-library/svelte";
import { tick } from "svelte";
import App from "../src/App.svelte";
import type { StoryInitialState } from "$lib/types.js";
import { pycmdMock } from "./setup";

function makeInitialState(overrides?: Partial<StoryInitialState>): StoryInitialState {
  return {
    cards: [
      { card_id: 1, word: "Haus", definition: "house", sentence: "Das ist ein Haus.", again_count: 3 },
      { card_id: 2, word: "Baum", definition: "tree", sentence: "", again_count: 1 },
    ],
    tweaks: [
      { label: "Shorter", prompt: "Make it shorter" },
    ],
    config: {
      card_view_mode: "compact",
      clickable_words: true,
      debug_mode: false,
      tts_configured: false,
      tts_auto_generate: false,
      card_selection: { strategy: "most_fails", days_back: 0, suspended: "exclude", limit: 10, randomize_order: true },
    },
    hobo_mode: { active: false, reason: "", prompt: "", provider_urls: [], prompt_too_long: false, prompt_length: 0, video_url: "" },
    fsrs_enabled: false,
    unmapped_note_types: [],
    is_dark_mode: false,
    version: "1.0.0",
    ...overrides,
  };
}

describe("App", () => {
  it("renders normal mode when hobo_mode is inactive", () => {
    window.__INITIAL_STATE__ = makeInitialState();
    render(App);
    expect(screen.getByText("Short Story Generator")).toBeInTheDocument();
    expect(screen.getByText("Generate Story")).toBeInTheDocument();
    expect(screen.getByText("Haus")).toBeInTheDocument();
    expect(screen.getByText("Baum")).toBeInTheDocument();
  });

  it("renders hobo mode when hobo_mode is active", () => {
    window.__INITIAL_STATE__ = makeInitialState({
      hobo_mode: {
        active: true,
        reason: "no_api_key",
        prompt: "Test hobo prompt",
        provider_urls: [
          { name: "ChatGPT", url: "https://chat.openai.com", supports_prefill: true, prefilled_url: null },
        ],
        prompt_too_long: false,
        prompt_length: 18,
        video_url: "",
      },
    });
    render(App);
    expect(screen.getByText("Hobo Mode")).toBeInTheDocument();
    expect(screen.getByText("Copy Prompt to Clipboard")).toBeInTheDocument();
    expect(screen.queryByText("Generate Story")).not.toBeInTheDocument();
  });

  it("shows card controls", () => {
    window.__INITIAL_STATE__ = makeInitialState();
    render(App);
    expect(screen.getByText("Strategy")).toBeInTheDocument();
    expect(screen.getByText(/Cards: 2/)).toBeInTheDocument();
  });

  it("removes card when remove button clicked", async () => {
    window.__INITIAL_STATE__ = makeInitialState();
    render(App);
    const removeButtons = screen.getAllByLabelText(/Remove/);
    expect(removeButtons.length).toBe(2);
    removeButtons[0]?.click();
    await tick();
    // After removing Haus, only Baum should be visible
    expect(screen.queryByText("Haus")).not.toBeInTheDocument();
    expect(screen.getByText("Baum")).toBeInTheDocument();
    expect(screen.getByText(/Cards: 1/)).toBeInTheDocument();
  });

  it("shows unmapped warning when unmapped note types present", () => {
    window.__INITIAL_STATE__ = makeInitialState({
      unmapped_note_types: ["Basic", "Cloze"],
    });
    render(App);
    expect(screen.getByText(/Unmapped note types/)).toBeInTheDocument();
    expect(screen.getByText(/Basic, Cloze/)).toBeInTheDocument();
  });

  it("renders empty state when no cards", () => {
    window.__INITIAL_STATE__ = makeInitialState({ cards: [] });
    render(App);
    expect(screen.getByText("No cards match the current filters for this deck. Try increasing Days back or changing the filters.")).toBeInTheDocument();
    expect(screen.getByText("Generate Story")).toBeDisabled();
    expect(screen.getByText("Strategy")).toBeInTheDocument();
  });

  it("recovers from an empty initial state after refresh", async () => {
    window.__INITIAL_STATE__ = makeInitialState({ cards: [] });
    render(App);

    const daysBackInput = screen.getByLabelText("Days back") as HTMLInputElement;
    daysBackInput.value = "7";
    daysBackInput.dispatchEvent(new Event("input", { bubbles: true }));

    const asyncCall = pycmdMock.mock.calls
      .map(([command]) => command)
      .find((command): command is string => command.startsWith("async_cmd:"));
    expect(asyncCall).toBeDefined();

    const payload = JSON.parse(asyncCall!.slice("async_cmd:".length));
    expect(payload.op).toBe("refresh_cards");

    window.onAsyncDone?.({
      id: payload.id,
      ok: true,
      result: {
        cards: [
          { card_id: 7, word: "Katze", definition: "cat", sentence: "Die Katze schläft.", again_count: 2 },
        ],
      },
    });

    await waitFor(() => {
      expect(screen.getByText("Katze")).toBeInTheDocument();
    });
    expect(screen.queryByText("No cards match the current filters for this deck. Try increasing Days back or changing the filters.")).not.toBeInTheDocument();
    expect(screen.getByText("Generate Story")).not.toBeDisabled();
  });

  it("refreshes cards as soon as days back input changes", async () => {
    window.__INITIAL_STATE__ = makeInitialState();
    render(App);

    const daysBackInput = screen.getByLabelText("Days back") as HTMLInputElement;
    daysBackInput.value = "7";
    daysBackInput.dispatchEvent(new Event("input", { bubbles: true }));

    await waitFor(() => {
      const asyncCall = pycmdMock.mock.calls
        .map(([command]) => command)
        .find((command): command is string => command.startsWith("async_cmd:"));

      expect(asyncCall).toBeDefined();
    });

    const asyncCall = pycmdMock.mock.calls
      .map(([command]) => command)
      .find((command): command is string => command.startsWith("async_cmd:"));
    const payload = JSON.parse(asyncCall!.slice("async_cmd:".length));

    expect(payload.op).toBe("refresh_cards");
    expect(payload.payload.days_back).toBe(7);

    window.onAsyncDone?.({
      id: payload.id,
      ok: true,
      result: {
        cards: [
          { card_id: 7, word: "Katze", definition: "cat", sentence: "Die Katze schläft.", again_count: 2 },
        ],
      },
    });

    await waitFor(() => {
      expect(screen.getByText("Katze")).toBeInTheDocument();
    });
    expect(screen.queryByText("Haus")).not.toBeInTheDocument();
    expect(screen.queryByText("Baum")).not.toBeInTheDocument();
  });

  it("renders settings gear button in header", () => {
    window.__INITIAL_STATE__ = makeInitialState();
    render(App);
    expect(screen.getByTitle("Settings")).toBeInTheDocument();
  });
});
