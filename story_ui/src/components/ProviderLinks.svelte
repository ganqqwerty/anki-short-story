<script lang="ts">
  import type { ProviderURL } from "$lib/types.js";

  interface Props {
    providers: ProviderURL[];
    promptTooLong: boolean;
  }

  let { providers, promptTooLong }: Props = $props();
</script>

{#if providers.length > 0}
  <div class="mt-4">
    <p class="mb-3 text-sm font-medium text-gray-700 dark:text-gray-300">
      Open in:
    </p>

    {#if promptTooLong}
      <p class="mb-3 text-xs text-amber-600 dark:text-amber-400">
        Prompt is too long for URL prefilling. Copy it first, then paste into your chosen provider.
      </p>
    {/if}

    <div class="grid grid-cols-2 gap-2 sm:grid-cols-4">
      {#each providers as provider}
        <a
          href={provider.supports_prefill && provider.prefilled_url && !promptTooLong
            ? provider.prefilled_url
            : provider.url}
          target="_blank"
          rel="noopener noreferrer"
          class="flex items-center justify-center rounded-lg border border-gray-300 bg-white px-4 py-3 text-sm font-medium text-gray-700 transition-colors hover:bg-gray-100 dark:border-gray-600 dark:bg-gray-800 dark:text-gray-300 dark:hover:bg-gray-700"
        >
          {provider.name}
        </a>
      {/each}
    </div>
  </div>
{/if}
