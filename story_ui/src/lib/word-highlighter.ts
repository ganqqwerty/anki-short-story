/**
 * Highlight target vocabulary words in story HTML.
 *
 * Takes generated story HTML and a list of cards, wraps matching words
 * in <span class="story-word" data-card-id="..."> for click handling.
 *
 * Matches longest words first (greedy) to avoid partial matches.
 * Case-insensitive matching.
 */

import type { Card } from "./types.js";

/**
 * Wrap target words in the story HTML with clickable spans.
 *
 * @param html - Raw story HTML from LLM
 * @param cards - Card list with words to highlight
 * @returns Modified HTML with word spans
 */
export function highlightWordsInStory(html: string, cards: Card[]): string {
  if (!html || cards.length === 0) return html;

  // Sort by word length descending (longest first) to prevent partial matches
  const sortedCards = [...cards].sort(
    (a, b) => b.word.length - a.word.length,
  );

  let result = html;

  for (const card of sortedCards) {
    const word = card.word;
    if (!word) continue;

    // Escape special regex characters in the word
    const escaped = word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

    // Match whole word, case-insensitive. Use word boundaries that work
    // with Unicode (lookbehind/lookahead for non-word characters or string edges)
    const pattern = new RegExp(
      `(?<![\\w\\p{L}])(${escaped})(?![\\w\\p{L}])`,
      "giu",
    );

    result = result.replace(pattern, (match) => {
      return `<span class="story-word" data-card-id="${card.card_id}">${match}</span>`;
    });
  }

  return result;
}
