<script lang="ts">
  import { openSettings } from "$lib/bridge.js";

  interface Props {
    unmappedNoteTypes: string[];
  }

  let { unmappedNoteTypes }: Props = $props();
</script>

{#if unmappedNoteTypes.length > 0}
  <div class="mb-4 rounded-lg border border-amber-400 bg-amber-50 p-4 dark:border-amber-600 dark:bg-amber-950">
    <p class="text-sm text-amber-800 dark:text-amber-200">
      <strong>Unmapped note types:</strong>
      {unmappedNoteTypes.join(", ")}.
      These note types don't have field mappings configured — cards from them are excluded.
    </p>
    <button
      class="mt-2 rounded bg-blue-600 px-4 py-2 text-sm text-white hover:bg-blue-700"
      onclick={() => openSettings()}
    >
      Open Settings
    </button>
  </div>
{/if}
