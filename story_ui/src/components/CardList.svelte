<script lang="ts">
  import type { Card } from "$lib/types.js";
  import CardTagCompact from "./CardTagCompact.svelte";
  import CardTagDetailed from "./CardTagDetailed.svelte";

  interface Props {
    cards: Card[];
    viewMode: "compact" | "detailed";
    onremove: (cardId: number) => void;
    onbrowse: (cardId: number) => void;
  }

  let { cards, viewMode, onremove, onbrowse }: Props = $props();
</script>

{#if cards.length === 0}
  <p class="py-4 text-sm text-gray-500 dark:text-gray-400">
    No cards match the current filters for this deck. Try increasing Days back or changing the filters.
  </p>
{:else if viewMode === "detailed"}
  <div class="mt-2 overflow-x-auto">
    <table class="w-full text-sm" data-testid="card-table">
      <thead>
        <tr class="border-b-2 border-gray-200 text-left text-xs text-gray-500 dark:border-gray-700 dark:text-gray-400">
          <th class="pb-2 pr-3 font-medium">Word</th>
          <th class="pb-2 pr-3 font-medium">Definition</th>
          <th class="pb-2 pr-3 font-medium">Sentence</th>
          <th class="pb-2 pr-3 text-center font-medium">Fails</th>
          <th class="pb-2 text-center font-medium"></th>
        </tr>
      </thead>
      <tbody>
        {#each cards as card (card.card_id)}
          <CardTagDetailed {card} {onremove} {onbrowse} />
        {/each}
      </tbody>
    </table>
  </div>
{:else}
  <div class="mt-2 flex flex-wrap gap-2" data-testid="card-tags">
    {#each cards as card (card.card_id)}
      <CardTagCompact {card} {onremove} {onbrowse} />
    {/each}
  </div>
{/if}
