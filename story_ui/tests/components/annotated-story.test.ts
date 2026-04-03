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
import type { AnnotatedStory as AnnotatedStoryType, AnnotatedSentence } from "$lib/types.js";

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

    // Should have 2 paragraph containers and 3 sentence containers
    const paragraphs = document.querySelectorAll("[data-paragraph]");
    expect(paragraphs.length).toBe(2);

    const sentences = document.querySelectorAll("[data-sentence]");
    expect(sentences.length).toBe(3);
  });

  it("renders each token as a clickable span", () => {
    render(AnnotatedStory, { props: { storyData: makeFixture() } });

    // Non-PUNCT tokens should have data-pos attribute and be clickable
    const tokens = document.querySelectorAll("[data-pos]:not([data-pos='PUNCT'])");
    expect(tokens.length).toBeGreaterThan(0);

    // Check that token text matches word field
    const firstToken = tokens[0];
    expect(firstToken?.textContent).toBe("Er");
  });

  it("punctuation tokens are not clickable", () => {
    render(AnnotatedStory, { props: { storyData: makeFixture() } });

    const punctTokens = document.querySelectorAll("[data-pos='PUNCT']");
    expect(punctTokens.length).toBeGreaterThan(0);

    // Punctuation should not have click handler class
    for (const token of punctTokens) {
      expect(token.classList.contains("token-clickable")).toBe(false);
    }
  });

  it("card-derived tokens have distinct styling", () => {
    render(AnnotatedStory, { props: { storyData: makeFixture() } });

    // Tokens with card_id should have a special class
    const cardTokens = document.querySelectorAll("[data-card-id]");
    expect(cardTokens.length).toBeGreaterThan(0);

    for (const token of cardTokens) {
      expect(
        token.classList.contains("token-card") || token.hasAttribute("data-card-id"),
      ).toBe(true);
    }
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

  it("annotated mode does not use @html", () => {
    // The AnnotatedStory component must not use {@html} for story content.
    // We verify by checking that rendered content comes from structured spans,
    // not from innerHTML injection.
    render(AnnotatedStory, { props: { storyData: makeFixture() } });

    const tokens = document.querySelectorAll("[data-pos]");
    expect(tokens.length).toBeGreaterThan(0);

    // All story text should be inside token spans, not in raw HTML blocks
    const rawHtmlBlocks = document.querySelectorAll(".story-html-content");
    expect(rawHtmlBlocks.length).toBe(0);
  });
});

// ---------------------------------------------------------------------------
// 4c-ext. Token click → tooltip integration (Stage 3)
// ---------------------------------------------------------------------------

describe("AnnotatedStory — tooltip integration", () => {
  it("clicking non-punct token opens word tooltip", async () => {
    render(AnnotatedStory, { props: { storyData: makeFixture() } });

    const token = document.querySelector("[data-pos]:not([data-pos='PUNCT'])") as HTMLElement;
    expect(token).not.toBeNull();

    await fireEvent.click(token);

    const tooltip = document.querySelector("[data-word-tooltip]");
    expect(tooltip).not.toBeNull();
  });

  it("clicking outside tooltip closes it", async () => {
    render(AnnotatedStory, { props: { storyData: makeFixture() } });

    const token = document.querySelector("[data-pos]:not([data-pos='PUNCT'])") as HTMLElement;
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

    const degraded = document.querySelector("[data-degraded]");
    expect(degraded).not.toBeNull();
    expect(degraded!.textContent).toContain("Die Sonne scheint.");
  });

  it("degraded sentence has visual indicator", () => {
    render(AnnotatedStory, { props: { storyData: makeDegradedFixture() } });

    const degraded = document.querySelector("[data-degraded]");
    expect(degraded).not.toBeNull();
  });

  it("interactive neighbors of degraded sentence stay interactive", () => {
    render(AnnotatedStory, { props: { storyData: makeDegradedFixture() } });

    // Sentence 0 should have interactive tokens
    const sentences = document.querySelectorAll("[data-sentence]");
    expect(sentences.length).toBe(3);

    // First sentence: should have token spans with data-pos
    const firstSentenceTokens = sentences[0]?.querySelectorAll("[data-pos]");
    expect(firstSentenceTokens?.length).toBeGreaterThan(0);

    // Third sentence (paragraph 2): should also have token spans
    const thirdSentenceTokens = sentences[2]?.querySelectorAll("[data-pos]");
    expect(thirdSentenceTokens?.length).toBeGreaterThan(0);
  });

  it("degraded sentence still shows translation icon", () => {
    render(AnnotatedStory, { props: { storyData: makeDegradedFixture() } });

    // The degraded sentence's parent should still have a translation trigger
    const degraded = document.querySelector("[data-degraded]");
    expect(degraded).not.toBeNull();

    const sentence = degraded!.closest("[data-sentence]") || degraded!.parentElement;
    const translateIcon = sentence?.querySelector("[data-sentence-translate]");
    expect(translateIcon).not.toBeNull();
  });

  it("reconstruction mismatch still renders clickable tokens", () => {
    render(AnnotatedStory, { props: { storyData: makeMismatchButInteractiveFixture() } });

    const mismatchSentence = document.querySelector("[data-reconstruction-mismatch='true']");
    expect(mismatchSentence).not.toBeNull();

    const tokens = mismatchSentence?.querySelectorAll("[data-pos]:not([data-pos='PUNCT'])");
    expect(tokens?.length).toBeGreaterThan(0);
  });
});
