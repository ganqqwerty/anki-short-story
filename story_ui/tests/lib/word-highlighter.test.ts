import { highlightWordsInStory } from "$lib/word-highlighter.js";
import type { Card } from "$lib/types.js";

const makeCard = (id: number, word: string): Card => ({
  card_id: id,
  word,
  definition: "",
  sentence: "",
  again_count: 1,
});

describe("highlightWordsInStory", () => {
  it("wraps matching words in clickable spans", () => {
    const html = "<p>Das Haus ist groß.</p>";
    const cards = [makeCard(1, "Haus")];
    const result = highlightWordsInStory(html, cards);
    expect(result).toContain('<span class="story-word" data-card-id="1">Haus</span>');
  });

  it("is case-insensitive", () => {
    const html = "<p>das haus ist groß.</p>";
    const cards = [makeCard(1, "Haus")];
    const result = highlightWordsInStory(html, cards);
    expect(result).toContain('<span class="story-word" data-card-id="1">haus</span>');
  });

  it("matches longest word first", () => {
    const html = "<p>Haustür und Haus</p>";
    const cards = [makeCard(1, "Haus"), makeCard(2, "Haustür")];
    const result = highlightWordsInStory(html, cards);
    // Haustür should be matched as a whole, not partially
    expect(result).toContain('data-card-id="2">Haustür</span>');
  });

  it("returns original HTML when no cards", () => {
    const html = "<p>Hello</p>";
    const result = highlightWordsInStory(html, []);
    expect(result).toBe(html);
  });

  it("returns original HTML when empty string", () => {
    const result = highlightWordsInStory("", [makeCard(1, "test")]);
    expect(result).toBe("");
  });

  it("handles multiple occurrences", () => {
    const html = "<p>Haus und Haus</p>";
    const cards = [makeCard(1, "Haus")];
    const result = highlightWordsInStory(html, cards);
    const matches = result.match(/story-word/g);
    expect(matches?.length).toBe(2);
  });

  it("escapes regex special characters in words", () => {
    const html = "<p>test (word) here</p>";
    const cards = [makeCard(1, "(word)")];
    const result = highlightWordsInStory(html, cards);
    expect(result).toContain("story-word");
  });
});
