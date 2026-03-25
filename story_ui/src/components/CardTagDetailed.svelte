<script lang="ts">
  import type { Card } from "$lib/types.js";

  interface Props {
    card: Card;
    onremove: (cardId: number) => void;
    onbrowse: (cardId: number) => void;
  }

  let { card, onremove, onbrowse }: Props = $props();

  let defExpanded = $state(false);
  let sentExpanded = $state(false);
</script>

<tr class="border-b border-gray-200 dark:border-gray-700">
  <td class="py-2 pr-3">
    <button
      class="cursor-pointer font-medium text-blue-600 hover:underline dark:text-blue-400"
      onclick={() => onbrowse(card.card_id)}
    >
      {card.word}
    </button>
  </td>
  <td class="max-w-48 py-2 pr-3">
    <div
      class="overflow-hidden transition-all"
      class:max-h-[4.5em]={!defExpanded}
      class:max-h-none={defExpanded}
    >
      <span class="text-sm text-gray-600 dark:text-gray-400">{card.definition}</span>
    </div>
    {#if card.definition.length > 80}
      <button
        class="cursor-pointer text-xs text-gray-400 hover:text-gray-600"
        onclick={() => defExpanded = !defExpanded}
      >
        {defExpanded ? "less" : "...more"}
      </button>
    {/if}
  </td>
  <td class="max-w-64 py-2 pr-3">
    {#if card.sentence}
      <div
        class="overflow-hidden transition-all"
        class:max-h-[4.5em]={!sentExpanded}
        class:max-h-none={sentExpanded}
      >
        <span class="text-sm text-gray-600 dark:text-gray-400">{card.sentence}</span>
      </div>
      {#if card.sentence.length > 100}
        <button
          class="cursor-pointer text-xs text-gray-400 hover:text-gray-600"
          onclick={() => sentExpanded = !sentExpanded}
        >
          {sentExpanded ? "less" : "...more"}
        </button>
      {/if}
    {/if}
  </td>
  <td class="py-2 pr-3 text-center text-sm text-gray-500">{card.again_count}</td>
  <td class="py-2 text-center">
    <button
      class="cursor-pointer text-gray-400 hover:text-red-600 dark:hover:text-red-400"
      onclick={() => onremove(card.card_id)}
      aria-label="Remove {card.word}"
    >
      &times;
    </button>
  </td>
</tr>
