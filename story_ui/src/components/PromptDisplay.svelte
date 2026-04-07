<script lang="ts">
  import { logger } from "$lib/logger.js";

  interface Props {
    prompt: string;
    isLoading: boolean;
    title?: string;
    copyLabel?: string;
  }

  let {
    prompt,
    isLoading,
    title = "Your prompt:",
    copyLabel = "Copy Prompt to Clipboard",
  }: Props = $props();
  let copied = $state(false);

  async function copyToClipboard(): Promise<void> {
    try {
      if (navigator.clipboard) {
        await navigator.clipboard.writeText(prompt);
      } else {
        // Fallback for older webviews
        const textarea = document.createElement("textarea");
        textarea.value = prompt;
        textarea.style.position = "fixed";
        textarea.style.left = "-9999px";
        document.body.appendChild(textarea);
        textarea.select();
        document.execCommand("copy");
        document.body.removeChild(textarea);
      }
      copied = true;
      setTimeout(() => { copied = false; }, 2000);
    } catch (e) {
      logger.error("Copy to clipboard failed", e);
    }
  }
</script>

<div class="mb-4">
  <p class="mb-2 text-sm font-medium text-gray-700 dark:text-gray-300">
    {title}
  </p>
  {#if isLoading}
    <div class="flex h-40 items-center justify-center rounded-lg border border-gray-300 bg-gray-50 dark:border-gray-600 dark:bg-gray-800">
      <span class="text-sm text-gray-500">Regenerating prompt...</span>
    </div>
  {:else}
    <textarea
      readonly
      class="w-full resize-y rounded-lg border border-gray-300 bg-gray-50 p-4 font-mono text-sm text-gray-700 focus:border-blue-500 focus:ring-1 focus:ring-blue-500 dark:border-gray-600 dark:bg-gray-800 dark:text-gray-300"
      rows="10"
      value={prompt}
    ></textarea>
  {/if}

  <button
    class="mt-3 rounded bg-blue-600 px-6 py-2.5 font-medium text-white transition-colors hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
    disabled={isLoading || !prompt}
    onclick={copyToClipboard}
  >
    {#if copied}
      Copied!
    {:else}
      {copyLabel}
    {/if}
  </button>
</div>
