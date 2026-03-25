<script lang="ts">
  import type { Card } from "$lib/types.js";

  interface Props {
    card: Card;
    onremove: (cardId: number) => void;
    onbrowse: (cardId: number) => void;
  }

  let { card, onremove, onbrowse }: Props = $props();
</script>

<span
  class="inline-flex items-center gap-1 rounded-full border border-gray-300 bg-gray-50 px-3 py-1 text-sm dark:border-gray-600 dark:bg-gray-800"
  title={card.definition}
>
  <button
    class="cursor-pointer font-medium text-blue-600 hover:underline dark:text-blue-400"
    onclick={() => onbrowse(card.card_id)}
  >
    {card.word}
  </button>
  <span class="text-xs text-gray-400">({card.again_count})</span>
  <button
    class="ml-1 cursor-pointer text-gray-400 hover:text-red-600 dark:hover:text-red-400"
    onclick={() => onremove(card.card_id)}
    aria-label="Remove {card.word}"
  >
    &times;
  </button>
</span>
