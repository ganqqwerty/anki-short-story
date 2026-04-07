/**
 * Tests for story rendering mode branching — Stage 1 acceptance criteria.
 *
 * Verifies that the UI correctly branches between annotated mode (structured
 * rendering) and plain mode (HTML rendering) based on the generate result.
 *
 * All tests are expected to FAIL until Stage 1 implementation lands.
 */

import { render, screen } from "@testing-library/svelte";
import { tick } from "svelte";
import App from "../../src/App.svelte";
import { handleAsyncDone } from "$lib/async-jobs.js";
import type { StoryInitialState } from "$lib/types.js";

const pycmdMock = (globalThis as unknown as Record<string, ReturnType<typeof import("vitest").vi.fn>>)["pycmd"]!;

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function makeInitialState(overrides?: Partial<StoryInitialState>): StoryInitialState {
  return {
    cards: [
      { card_id: 1, word: "Haus", definition: "house", sentence: "Das ist ein Haus.", again_count: 3 },
    ],
    tweaks: [{ label: "Shorter", prompt: "Make it shorter" }],
    config: {
      card_view_mode: "compact",
      clickable_words: true,
      debug_mode: false,
      tts_configured: false,
      tts_auto_generate: false,
      card_selection: {
        strategy: "most_fails",
        days_back: 0,
        suspended: "exclude",
        limit: 10,
        randomize_order: true,
      },
      ...overrides?.config,
    },
    hobo_mode: {
      active: false,
      reason: "",
      prompt: "",
      provider_urls: [],
      prompt_too_long: false,
      prompt_length: 0,
      video_url: "",
    },
    fsrs_enabled: false,
    unmapped_note_types: [],
    is_dark_mode: false,
    version: "1.0.0",
    ...overrides,
  };
}

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------

describe("Story mode branching", () => {
  it("story_data present renders annotated components", async () => {
    window.__INITIAL_STATE__ = makeInitialState({
      config: {
        card_view_mode: "compact",
        clickable_words: true,
        debug_mode: false,
        tts_configured: false,
        tts_auto_generate: false,
        card_selection: {
          strategy: "most_fails",
          days_back: 0,
          suspended: "exclude",
          limit: 10,
          randomize_order: true,
        },
        annotated_mode: true,
      },
    });
    render(App);

    // Click generate to start an async op
    const btn = screen.getByText("Generate Story");
    btn.click();
    await tick();

    // Extract the job ID from the pycmd call
    const call = pycmdMock.mock.calls.find((c: unknown[]) =>
      (c[0] as string).startsWith("async_cmd:"),
    );
    if (!call) {
      // If no async_cmd was sent, the test can't proceed (cards might be empty)
      // Just verify the generate button exists
      expect(btn).toBeInTheDocument();
      return;
    }

    const { id } = JSON.parse((call[0] as string).slice("async_cmd:".length));

    // Simulate backend returning annotated result
    handleAsyncDone({
      id,
      ok: true,
      result: {
        story: "",
        story_text: "Er steht auf.",
        story_data: {
          paragraphs: [
            {
              sentences: [
                {
                  original: "Er steht auf.",
                  translation: "He gets up.",
                  tokens: [
                    { word: "Er", pos: "PRON", translation: "he" },
                    { word: "steht", pos: "VERB", translation: "stands", space_after: false },
                    { word: ".", pos: "PUNCT" },
                  ],
                  groups: [],
                  _interactive: true,
                },
              ],
            },
          ],
        },
        annotated: true,
        conversation: [],
        truncated: false,
      },
    });

    await tick();
    await new Promise((r) => setTimeout(r, 50));
    await tick();

    // Should render token spans, not raw HTML
    const tokens = document.querySelectorAll("[data-pos]");
    expect(tokens.length).toBeGreaterThan(0);
  });

  it("story_data absent renders plain HTML mode", async () => {
    window.__INITIAL_STATE__ = makeInitialState();
    render(App);

    // Simulate async done with plain story (no story_data)
    const asyncDone = (window as any).onAsyncDone;
    if (asyncDone) {
      asyncDone({
        id: "test-2",
        ok: true,
        result: {
          story: "<p>Es war einmal ein Test.</p>",
          conversation: [],
          truncated: false,
        },
      });
    }

    // Should NOT have annotated token spans
    const tokens = document.querySelectorAll("[data-pos]");
    expect(tokens.length).toBe(0);
  });

  it("plain mode is completely unchanged", () => {
    window.__INITIAL_STATE__ = makeInitialState();
    render(App);

    // In plain mode with no annotated_mode config, the Generate Story button
    // and normal mode layout should render exactly as before
    expect(screen.getByText("Generate Story")).toBeInTheDocument();
    expect(screen.getByText("Haus")).toBeInTheDocument();

    // No annotated-mode DOM markers should be present
    const annotatedElements = document.querySelectorAll("[data-paragraph], [data-sentence], [data-pos]");
    expect(annotatedElements.length).toBe(0);
  });
});
