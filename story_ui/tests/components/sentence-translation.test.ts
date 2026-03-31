/**
 * Tests for sentence translation popover — Stage 1 acceptance criteria.
 *
 * Tests that clicking a sentence translation icon shows the translation
 * in a popover, and that the popover can be closed.
 *
 * All tests are expected to FAIL until Stage 1 implementation lands.
 */

import { render, screen, fireEvent } from "@testing-library/svelte";
import AnnotatedStory from "../../src/components/AnnotatedStory.svelte";
import type { AnnotatedStory as AnnotatedStoryType } from "$lib/types.js";

// ---------------------------------------------------------------------------
// Fixture
// ---------------------------------------------------------------------------

function makeFixture(): AnnotatedStoryType {
  return {
    paragraphs: [
      {
        sentences: [
          {
            original: "Er steht auf.",
            translation: "He gets up.",
            tokens: [
              { word: "Er", translation: "he", pos: "PRON", lemma: "er" },
              { word: "steht", translation: "stands", pos: "VERB", lemma: "aufstehen", space_after: false },
              { word: ".", pos: "PUNCT" },
            ],
            groups: [],
            _interactive: true,
          },
          {
            original: "Die Sonne scheint.",
            translation: "The sun is shining.",
            tokens: [
              { word: "Die", translation: "the", pos: "DET", lemma: "die" },
              { word: "Sonne", translation: "sun", pos: "NOUN", lemma: "Sonne" },
              { word: "scheint", translation: "shines", pos: "VERB", lemma: "scheinen", space_after: false },
              { word: ".", pos: "PUNCT" },
            ],
            groups: [],
            _interactive: true,
          },
        ],
      },
    ],
  };
}

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------

describe("Sentence translation", () => {
  it("translation icon appears at end of each sentence", () => {
    render(AnnotatedStory, { props: { storyData: makeFixture() } });

    const icons = document.querySelectorAll("[data-sentence-translate]");
    expect(icons.length).toBe(2);
  });

  it("clicking icon shows translation text", async () => {
    render(AnnotatedStory, { props: { storyData: makeFixture() } });

    const icon = document.querySelector("[data-sentence-translate]")!;
    expect(icon).not.toBeNull();

    await fireEvent.click(icon);

    const popover = document.querySelector("[data-sentence-translation-popover]");
    expect(popover).not.toBeNull();
    expect(popover!.textContent).toContain("He gets up.");
  });

  it("clicking outside closes popover", async () => {
    render(AnnotatedStory, { props: { storyData: makeFixture() } });

    const icon = document.querySelector("[data-sentence-translate]")!;
    await fireEvent.click(icon);

    // Popover should be visible
    expect(document.querySelector("[data-sentence-translation-popover]")).not.toBeNull();

    // Click outside
    await fireEvent.click(document.body);

    // Popover should be gone
    expect(document.querySelector("[data-sentence-translation-popover]")).toBeNull();
  });
});
