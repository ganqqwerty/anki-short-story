<script lang="ts">
  import { openBrowser } from "$lib/bridge.js";
  import type { Card } from "$lib/types.js";
  import { highlightWordsInStory } from "$lib/word-highlighter.js";

  interface Props {
    storyHtml: string;
    cards: Card[];
    clickableWords: boolean;
  }

  let { storyHtml, cards, clickableWords }: Props = $props();

  let processedHtml = $derived(
    clickableWords ? highlightWordsInStory(storyHtml, cards) : storyHtml,
  );

  function handleClick(event: MouseEvent): void {
    const target = event.target as HTMLElement;
    if (target.classList.contains("story-word")) {
      const cardId = target.dataset["cardId"];
      if (cardId) {
        openBrowser(parseInt(cardId, 10));
      }
    }
  }
</script>

{#if storyHtml}
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <!-- svelte-ignore a11y_click_events_have_key_events -->
  <div
    class="story-content prose prose-sm mt-4 max-w-none rounded-lg bg-gray-50 p-6 dark:prose-invert dark:bg-gray-800/50"
    onclick={handleClick}
  >
    {@html processedHtml}
  </div>
{/if}

<style>
  :global(.story-word) {
    cursor: pointer;
    font-weight: 600;
    color: var(--tw-prose-links, #2563eb);
    text-decoration: underline;
    text-decoration-style: dotted;
    text-underline-offset: 3px;
  }
  :global(.story-word:hover) {
    color: var(--tw-prose-links, #1d4ed8);
    text-decoration-style: solid;
  }
</style>
