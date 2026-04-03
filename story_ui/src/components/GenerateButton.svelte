<script lang="ts">
  interface Props {
    isGenerating: boolean;
    statusMessage: string;
    disabled: boolean;
    ongenerate: () => void;
  }

  let { isGenerating, statusMessage, disabled, ongenerate }: Props = $props();
</script>

<div class="flex items-center gap-3">
  <button
    type="button"
    data-generate-story
    class="rounded bg-blue-600 px-6 py-2.5 font-medium text-white transition-colors hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
    disabled={isGenerating || disabled}
    onclick={ongenerate}
  >
    {#if isGenerating}
      Generating...
    {:else}
      Generate Story
    {/if}
  </button>
  {#if statusMessage}
    <span class="text-sm text-gray-500 dark:text-gray-400">{statusMessage}</span>
  {/if}
</div>
