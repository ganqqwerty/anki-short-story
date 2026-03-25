<script lang="ts">
  import { openSettings } from "$lib/bridge.js";

  interface Props {
    reason: string;
    videoUrl: string;
  }

  let { reason, videoUrl }: Props = $props();
</script>

<div class="mb-6 rounded-lg border border-amber-400 bg-amber-50 p-5 dark:border-amber-600 dark:bg-amber-950">
  <h3 class="mb-2 text-lg font-semibold text-amber-800 dark:text-amber-200">
    Hobo Mode
  </h3>

  {#if reason === "no_api_key"}
    <p class="text-sm text-amber-700 dark:text-amber-300">
      No API key configured. Copy the prompt below and paste it into your
      favorite AI chatbot. To use automatic story generation,
      <button
        class="cursor-pointer font-medium text-blue-600 underline hover:text-blue-800 dark:text-blue-400 dark:hover:text-blue-300"
        onclick={() => openSettings()}
      >
        add an API key in Settings
      </button>.
    </p>
  {:else}
    <p class="text-sm text-amber-700 dark:text-amber-300">
      Hobo Mode is enabled in settings. Copy the prompt below and paste it
      into your favorite AI chatbot.
      <button
        class="cursor-pointer font-medium text-blue-600 underline hover:text-blue-800 dark:text-blue-400 dark:hover:text-blue-300"
        onclick={() => openSettings()}
      >
        Settings
      </button>
    </p>
  {/if}

  {#if videoUrl}
    <div class="mt-4 overflow-hidden rounded">
      <iframe
        src={videoUrl}
        title="Hobo Mode tutorial"
        class="h-48 w-full max-w-sm"
        frameborder="0"
        allowfullscreen
      ></iframe>
    </div>
  {/if}
</div>
