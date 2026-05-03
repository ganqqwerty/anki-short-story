/**
 * Tests for annotated story rendering — Stage 1 acceptance criteria.
 *
 * Tests the AnnotatedStory component (to be created) which renders
 * structured paragraphs, sentences, and tokens from story_data.
 *
 * All tests are expected to FAIL until Stage 1 implementation lands:
 * the AnnotatedStory component does not exist yet.
 */

import { render, screen, fireEvent } from "@testing-library/svelte";
import AnnotatedStory from "../../src/components/AnnotatedStory.svelte";
import type { AnnotatedStory as AnnotatedStoryType } from "$lib/types.js";

// ---------------------------------------------------------------------------
// Fixture helpers
// ---------------------------------------------------------------------------

function makeFixture(): AnnotatedStoryType {
  return {
    paragraphs: [
      {
        sentences: [
          {
            original: "Er steht jeden Tag auf.",
            translation: "He gets up every day.",
            tokens: [
              { word: "Er", translation: "he", pos: "PRON", lemma: "er", ipa: "/eːɐ̯/" },
              { word: "steht", translation: "stands", pos: "VERB", lemma: "aufstehen", ipa: "/ʃteːt/", group: 1, card_id: 1001 },
              { word: "jeden", translation: "every", pos: "DET", lemma: "jeder" },
              { word: "Tag", translation: "day", pos: "NOUN", lemma: "Tag", ipa: "/taːk/" },
              { word: "auf", translation: "up", pos: "PART", lemma: "auf", group: 1, card_id: 1001, space_after: false },
              { word: ".", pos: "PUNCT" },
            ],
            groups: [{ id: 1, phrase: "aufstehen", translation: "to get up" }],
            _interactive: true,
          },
          {
            original: "Die Sonne scheint.",
            translation: "The sun is shining.",
            tokens: [
              { word: "Die", translation: "the", pos: "DET", lemma: "die" },
              { word: "Sonne", translation: "sun", pos: "NOUN", lemma: "Sonne", ipa: "/ˈzɔnə/" },
              { word: "scheint", translation: "shines", pos: "VERB", lemma: "scheinen", space_after: false },
              { word: ".", pos: "PUNCT" },
            ],
            groups: [],
            _interactive: true,
          },
        ],
      },
      {
        sentences: [
          {
            original: "Es war ein guter Tag.",
            translation: "It was a good day.",
            tokens: [
              { word: "Es", translation: "it", pos: "PRON", lemma: "es" },
              { word: "war", translation: "was", pos: "AUX", lemma: "sein" },
              { word: "ein", translation: "a", pos: "DET", lemma: "ein" },
              { word: "guter", translation: "good", pos: "ADJ", lemma: "gut" },
              { word: "Tag", translation: "day", pos: "NOUN", lemma: "Tag", space_after: false },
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

function makeDegradedFixture(): AnnotatedStoryType {
  const fixture = makeFixture();
  // Mark sentence 1 as degraded
  fixture.paragraphs[0].sentences[1]._interactive = false;
  return fixture;
}

function makeMismatchButInteractiveFixture(): AnnotatedStoryType {
  const fixture = makeFixture();
  fixture.paragraphs[0].sentences[1]._interactive = true;
  fixture.paragraphs[0].sentences[1]._reconstruction_ok = false;
  fixture.paragraphs[0].sentences[1].tokens[1].word = "Sone";
  return fixture;
}

// ---------------------------------------------------------------------------
// 4b. Structured rendering tests
// ---------------------------------------------------------------------------

describe("AnnotatedStory", () => {
  it("renders paragraphs and sentences from story_data", () => {
    render(AnnotatedStory, { props: { storyData: makeFixture() } });

    const paragraphs = document.querySelectorAll("[data-paragraph]");
    expect(paragraphs.length).toBe(2);

    const sentences = document.querySelectorAll("[data-sentence]");
    expect(sentences.length).toBe(3);
  });

  it("renders interactive tokens as buttons", () => {
    render(AnnotatedStory, { props: { storyData: makeFixture() } });

    expect(screen.getByRole("button", { name: "Inspect Er" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Inspect steht" })).toBeInTheDocument();
  });

  it("does not underline every annotated token by default", () => {
    render(AnnotatedStory, { props: { storyData: makeFixture() } });

    expect(document.head.textContent).not.toMatch(/token-clickable[\s\S]*text-decoration:\s*underline/);
    expect(document.head.textContent).not.toMatch(/token-clickable[\s\S]*text-decoration-style:\s*dotted/);
  });

  it("does not expose punctuation as interactive controls", () => {
    render(AnnotatedStory, { props: { storyData: makeFixture() } });

    expect(screen.queryByRole("button", { name: "Inspect ." })).toBeNull();
  });

  it("keeps card-linked metadata on linked tokens", () => {
    render(AnnotatedStory, { props: { storyData: makeFixture() } });

    const cardTokens = document.querySelectorAll("[data-card-id]");
    expect(cardTokens.length).toBeGreaterThan(0);
    expect(screen.getByRole("button", { name: "Inspect steht" })).toHaveAttribute("data-card-id", "1001");
  });

  it("spaces between tokens respect space_after", () => {
    render(AnnotatedStory, { props: { storyData: makeFixture() } });

    // Find the sentence text — "auf." should have no space between them
    const sentenceEl = document.querySelector("[data-sentence]");
    expect(sentenceEl).not.toBeNull();

    const text = sentenceEl!.textContent || "";
    // "auf." should appear without space
    expect(text).toContain("auf.");
    // "Er steht" should have a space
    expect(text).toContain("Er steht");
  });

  it("renders visible story text from structured tokens", () => {
    render(AnnotatedStory, { props: { storyData: makeFixture() } });

    const firstSentence = document.querySelector("[data-sentence]");
    expect(firstSentence?.textContent).toContain("Er steht jeden Tag auf.");
    expect(document.querySelectorAll(".story-html-content")).toHaveLength(0);
  });
});

// ---------------------------------------------------------------------------
// 4c-ext. Token click → tooltip integration (Stage 3)
// ---------------------------------------------------------------------------

describe("AnnotatedStory — tooltip integration", () => {
  it("clicking non-punct token opens word tooltip", async () => {
    render(AnnotatedStory, { props: { storyData: makeFixture() } });

    const token = screen.getByRole("button", { name: "Inspect Er" });
    await fireEvent.click(token);

    expect(document.querySelector("[data-word-tooltip]")).not.toBeNull();
    expect(screen.getByText("Translation")).toBeInTheDocument();
  });

  it("clicking outside tooltip closes it", async () => {
    render(AnnotatedStory, { props: { storyData: makeFixture() } });

    const token = screen.getByRole("button", { name: "Inspect Er" });
    await fireEvent.click(token);

    expect(document.querySelector("[data-word-tooltip]")).not.toBeNull();

    await fireEvent.click(document.body);

    expect(document.querySelector("[data-word-tooltip]")).toBeNull();
  });
});

// ---------------------------------------------------------------------------
// 4d. Degraded sentence tests
// ---------------------------------------------------------------------------

describe("AnnotatedStory — degraded sentences", () => {
  it("degraded sentence renders original text", () => {
    render(AnnotatedStory, { props: { storyData: makeDegradedFixture() } });

    expect(screen.getByText("Die Sonne scheint.")).toBeInTheDocument();
    expect(document.querySelector("[data-degraded]")).not.toBeNull();
  });

  it("degraded sentence has visual indicator", () => {
    render(AnnotatedStory, { props: { storyData: makeDegradedFixture() } });

    const degraded = document.querySelector("[data-degraded]");
    expect(degraded).not.toBeNull();
  });

  it("interactive neighbors of degraded sentence stay interactive", () => {
    render(AnnotatedStory, { props: { storyData: makeDegradedFixture() } });

    expect(screen.getByRole("button", { name: "Inspect Er" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Inspect Es" })).toBeInTheDocument();
  });

  it("degraded sentence still shows translation icon", () => {
    render(AnnotatedStory, { props: { storyData: makeDegradedFixture() } });

    // The degraded sentence's parent should still have a translation trigger
    const degraded = document.querySelector("[data-degraded]");
    expect(degraded).not.toBeNull();

    const sentence = degraded!.closest("[data-sentence]") || degraded!.parentElement;
    const translateIcon = sentence?.querySelector("[data-sentence-translate]");
    expect(translateIcon).not.toBeNull();
    expect(screen.getAllByRole("button", { name: "Toggle sentence translation" }).length).toBeGreaterThan(0);
  });

  it("reconstruction mismatch still renders clickable tokens", () => {
    render(AnnotatedStory, { props: { storyData: makeMismatchButInteractiveFixture() } });

    const mismatchSentence = document.querySelector("[data-reconstruction-mismatch='true']");
    expect(mismatchSentence).not.toBeNull();

    expect(screen.getByRole("button", { name: "Inspect Die" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Inspect Sone" })).toBeInTheDocument();
  });
});
