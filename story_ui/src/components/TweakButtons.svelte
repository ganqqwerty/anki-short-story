<script lang="ts">
  import type { Tweak } from "$lib/types.js";

  interface Props {
    tweaks: Tweak[];
    disabled: boolean;
    ontweak: (index: number) => void;
  }

  let { tweaks, disabled, ontweak }: Props = $props();
</script>

{#if tweaks.length > 0}
  <div class="mt-4 flex flex-wrap gap-2">
    <span class="self-center text-sm text-gray-500 dark:text-gray-400">Tweak:</span>
    {#each tweaks as tweak, index}
      <button
        class="rounded-full border border-gray-300 bg-white px-4 py-1.5 text-sm transition-colors hover:bg-gray-100 disabled:cursor-not-allowed disabled:opacity-50 dark:border-gray-600 dark:bg-gray-800 dark:hover:bg-gray-700"
        {disabled}
        onclick={() => ontweak(index)}
      >
        {tweak.label}
      </button>
    {/each}
  </div>
{/if}
