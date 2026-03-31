/**
 * Tests for the word tooltip component — Stage 3 acceptance criteria.
 *
 * Tests the WordTooltip component (to be created) which shows
 * translation/POS/lemma/IPA for all tokens, plus a Card tab for
 * card-derived tokens.
 *
 * All tests are expected to FAIL until Stage 3 implementation lands.
 */

import { render, screen, fireEvent } from "@testing-library/svelte";
import WordTooltip from "../../src/components/WordTooltip.svelte";
import type { AnnotatedToken, CardMapEntry } from "$lib/types.js";

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function makeToken(overrides?: Partial<AnnotatedToken>): AnnotatedToken {
  return {
    word: "geht",
    translation: "goes",
    pos: "VERB",
    lemma: "gehen",
    ipa: "/ɡeːt/",
    ...overrides,
  };
}

function makeCardEntry(): CardMapEntry {
  return {
    word: "gehen",
    definition: "to go, to walk",
    sentence: "Er geht zur Schule.",
  };
}

// ---------------------------------------------------------------------------
// 4a. Translation tab
// ---------------------------------------------------------------------------

describe("WordTooltip — Translation tab", () => {
  it("renders word and IPA", () => {
    render(WordTooltip, {
      props: { token: makeToken(), onclose: () => {} },
    });

    const tooltip = document.querySelector("[data-word-tooltip]");
    expect(tooltip).not.toBeNull();
    expect(tooltip!.textContent).toContain("geht");
    expect(tooltip!.textContent).toContain("/ɡeːt/");
  });

  it("renders translation and human-readable POS", () => {
    render(WordTooltip, {
      props: { token: makeToken(), onclose: () => {} },
    });

    const tooltip = document.querySelector("[data-word-tooltip]");
    expect(tooltip!.textContent).toContain("goes");
    // Should show "Verb" not "VERB"
    expect(tooltip!.textContent).toContain("Verb");
    expect(tooltip!.textContent).not.toContain("VERB");
  });

  it("renders lemma", () => {
    render(WordTooltip, {
      props: { token: makeToken(), onclose: () => {} },
    });

    const lemmaEl = document.querySelector("[data-tooltip-lemma]");
    expect(lemmaEl).not.toBeNull();
    expect(lemmaEl!.textContent).toContain("gehen");
  });

  it("hides missing IPA field", () => {
    render(WordTooltip, {
      props: { token: makeToken({ ipa: undefined }), onclose: () => {} },
    });

    const ipaEl = document.querySelector("[data-tooltip-ipa]");
    expect(ipaEl).toBeNull();
  });

  it("hides missing lemma field", () => {
    render(WordTooltip, {
      props: { token: makeToken({ lemma: undefined }), onclose: () => {} },
    });

    const lemmaEl = document.querySelector("[data-tooltip-lemma]");
    expect(lemmaEl).toBeNull();
  });

  it("hides missing translation field", () => {
    render(WordTooltip, {
      props: { token: makeToken({ translation: undefined }), onclose: () => {} },
    });

    const transEl = document.querySelector("[data-tooltip-translation]");
    expect(transEl).toBeNull();
  });

  it("shows close button", () => {
    render(WordTooltip, {
      props: { token: makeToken(), onclose: () => {} },
    });

    const closeBtn = document.querySelector("[data-tooltip-close]");
    expect(closeBtn).not.toBeNull();
  });
});

// ---------------------------------------------------------------------------
// 4b. Card tab
// ---------------------------------------------------------------------------

describe("WordTooltip — Card tab", () => {
  it("card tab appears for card-derived token", () => {
    render(WordTooltip, {
      props: {
        token: makeToken({ card_id: 1001 }),
        cardEntry: makeCardEntry(),
        onclose: () => {},
      },
    });

    const cardTab = document.querySelector("[data-tooltip-card-tab]");
    expect(cardTab).not.toBeNull();
  });

  it("card tab shows definition and sentence", () => {
    render(WordTooltip, {
      props: {
        token: makeToken({ card_id: 1001 }),
        cardEntry: makeCardEntry(),
        onclose: () => {},
      },
    });

    const cardTab = document.querySelector("[data-tooltip-card-tab]");
    expect(cardTab!.textContent).toContain("to go, to walk");
    expect(cardTab!.textContent).toContain("Er geht zur Schule.");
  });

  it("go to card button calls openBrowser", async () => {
    const { pycmdMock } = await import("../setup.js");

    render(WordTooltip, {
      props: {
        token: makeToken({ card_id: 1001 }),
        cardEntry: makeCardEntry(),
        onclose: () => {},
      },
    });

    const goToBtn = document.querySelector("[data-go-to-card]") as HTMLButtonElement;
    expect(goToBtn).not.toBeNull();

    await fireEvent.click(goToBtn);

    expect(pycmdMock).toHaveBeenCalledWith(
      expect.stringContaining("open_browser:1001"),
    );
  });

  it("no card tab for regular token", () => {
    render(WordTooltip, {
      props: {
        token: makeToken(), // No card_id
        onclose: () => {},
      },
    });

    const cardTab = document.querySelector("[data-tooltip-card-tab]");
    expect(cardTab).toBeNull();
  });
});
