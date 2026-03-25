<script lang="ts">
  import type { CardSelectionConfig } from "$lib/types.js";

  interface Props {
    config: CardSelectionConfig;
    fsrsEnabled: boolean;
    limit: number;
    viewMode: "compact" | "detailed";
    cardCount: number;
    onControlChanged: (changes: Partial<CardSelectionConfig>) => void;
    onLimitChanged: (delta: number) => void;
    onViewModeToggle: () => void;
  }

  let {
    config,
    fsrsEnabled,
    limit,
    viewMode,
    cardCount,
    onControlChanged,
    onLimitChanged,
    onViewModeToggle,
  }: Props = $props();

  const strategies = [
    { value: "most_fails", label: "Most fails" },
    { value: "most_fails_hards", label: "Most fails+hards" },
    { value: "hardest", label: "Hardest (FSRS)", fsrs: true },
    { value: "fragile", label: "Fragile (FSRS)", fsrs: true },
    { value: "forgotten", label: "Forgotten (FSRS)", fsrs: true },
  ];

  const suspendedOptions = [
    { value: "exclude", label: "Exclude suspended" },
    { value: "include", label: "Include suspended" },
    { value: "only", label: "Only suspended" },
  ];
</script>

<div class="mb-4 flex flex-wrap items-center gap-3">
  <!-- Strategy -->
  <label class="flex items-center gap-1.5 text-sm text-gray-600 dark:text-gray-400">
    Strategy
    <select
      class="rounded border border-gray-300 bg-white px-2 py-1 text-sm dark:border-gray-600 dark:bg-gray-800 dark:text-gray-200"
      value={config.strategy}
      onchange={(e) => onControlChanged({ strategy: (e.target as HTMLSelectElement).value })}
    >
      {#each strategies as s}
        {#if !s.fsrs || fsrsEnabled}
          <option value={s.value}>{s.label}</option>
        {/if}
      {/each}
    </select>
  </label>

  <!-- Days back -->
  <label class="flex items-center gap-1.5 text-sm text-gray-600 dark:text-gray-400">
    Days back
    <input
      type="number"
      min="0"
      value={config.days_back}
      class="w-16 rounded border border-gray-300 bg-white px-2 py-1 text-sm dark:border-gray-600 dark:bg-gray-800 dark:text-gray-200"
      onchange={(e) => onControlChanged({ days_back: parseInt((e.target as HTMLInputElement).value) || 0 })}
    />
  </label>

  <!-- Suspended -->
  <label class="flex items-center gap-1.5 text-sm text-gray-600 dark:text-gray-400">
    Suspended
    <select
      class="rounded border border-gray-300 bg-white px-2 py-1 text-sm dark:border-gray-600 dark:bg-gray-800 dark:text-gray-200"
      value={config.suspended}
      onchange={(e) => onControlChanged({ suspended: (e.target as HTMLSelectElement).value })}
    >
      {#each suspendedOptions as opt}
        <option value={opt.value}>{opt.label}</option>
      {/each}
    </select>
  </label>

  <!-- Limit controls -->
  <div class="flex items-center gap-1.5 text-sm text-gray-600 dark:text-gray-400">
    <span>Cards: {cardCount} (limit {limit})</span>
    <button
      class="rounded border border-gray-300 px-2 py-0.5 text-xs hover:bg-gray-100 dark:border-gray-600 dark:hover:bg-gray-700"
      onclick={() => onLimitChanged(-5)}
    >-5</button>
    <button
      class="rounded border border-gray-300 px-2 py-0.5 text-xs hover:bg-gray-100 dark:border-gray-600 dark:hover:bg-gray-700"
      onclick={() => onLimitChanged(5)}
    >+5</button>
  </div>

  <!-- View mode toggle -->
  <button
    class="ml-auto rounded border border-gray-300 px-3 py-1 text-sm hover:bg-gray-100 dark:border-gray-600 dark:hover:bg-gray-700"
    onclick={onViewModeToggle}
  >
    {viewMode === "compact" ? "Detailed view" : "Compact view"}
  </button>
</div>
