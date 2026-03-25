<script lang="ts">
  interface Props {
    configured: boolean;
    hasAudio: boolean;
    isPlaying: boolean;
    statusMessage: string;
    onplay: () => void;
    onstop: () => void;
    ondownload: () => void;
  }

  let { configured, hasAudio, isPlaying, statusMessage, onplay, onstop, ondownload }: Props = $props();
</script>

{#if configured}
  <div class="mt-4 flex items-center gap-3">
    {#if hasAudio}
      <button
        class="rounded border border-gray-300 px-4 py-1.5 text-sm transition-colors hover:bg-gray-100 dark:border-gray-600 dark:hover:bg-gray-700"
        onclick={isPlaying ? onstop : onplay}
      >
        {isPlaying ? "Stop" : "Play"}
      </button>
      <button
        class="rounded border border-gray-300 px-4 py-1.5 text-sm transition-colors hover:bg-gray-100 dark:border-gray-600 dark:hover:bg-gray-700"
        onclick={ondownload}
      >
        Download
      </button>
    {/if}
    {#if statusMessage}
      <span class="text-sm text-gray-500 dark:text-gray-400">{statusMessage}</span>
    {/if}
  </div>
{/if}
