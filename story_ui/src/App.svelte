<script lang="ts">
  import "./app.css";
  import type { Card, CardsRefreshResult, StoryInitialState } from "$lib/types.js";
  import { handleAsyncDone, handleAsyncProgress, startAsyncOp } from "$lib/async-jobs.js";
  import { openBrowser, registerCallbacks, toggleViewMode } from "$lib/bridge.js";
  import { logger } from "$lib/logger.js";
  import Header from "./components/Header.svelte";
  import UnmappedWarning from "./components/UnmappedWarning.svelte";
  import CardControls from "./components/CardControls.svelte";
  import CardList from "./components/CardList.svelte";
  import NormalMode from "./components/NormalMode.svelte";
  import HoboMode from "./components/HoboMode.svelte";
  import { onMount } from "svelte";

  // Read initial state from Python
  const initialState: StoryInitialState = window.__INITIAL_STATE__ ?? {
    cards: [],
    tweaks: [],
    config: {
      card_view_mode: "compact",
      clickable_words: true,
      debug_mode: false,
      tts_configured: false,
      tts_auto_generate: true,
      card_selection: { strategy: "most_fails", days_back: 0, suspended: "exclude", limit: 10, randomize_order: true },
    },
    hobo_mode: { active: false, reason: "", prompt: "", provider_urls: [], prompt_too_long: false, prompt_length: 0, video_url: "" },
    fsrs_enabled: false,
    unmapped_note_types: [],
    is_dark_mode: false,
    version: "",
  };

  // Reactive state
  let cards = $state<Card[]>(initialState.cards);
  let removedCardIds = $state(new Set<number>());
  let viewMode = $state(initialState.config.card_view_mode);
  let currentLimit = $state(initialState.config.card_selection.limit);

  // Derived
  let visibleCards = $derived(
    cards.filter(c => !removedCardIds.has(c.card_id))
  );

  function getVisibleCardIds(): number[] {
    return visibleCards.map(c => c.card_id);
  }

  // Hobo mode ref for prompt regeneration
  let hoboModeRef: HoboMode | null = $state(null);

  function handleRemoveCard(cardId: number): void {
    removedCardIds = new Set([...removedCardIds, cardId]);
    // In hobo mode, regenerate prompt when cards change
    if (initialState.hobo_mode.active && hoboModeRef) {
      hoboModeRef.regeneratePrompt();
    }
  }

  function handleBrowse(cardId: number): void {
    openBrowser(cardId);
  }

  function handleViewModeToggle(): void {
    viewMode = viewMode === "compact" ? "detailed" : "compact";
    toggleViewMode();
  }

  function handleLimitChanged(delta: number): void {
    const newLimit = Math.max(5, currentLimit + delta);
    if (newLimit !== currentLimit) {
      currentLimit = newLimit;
      refreshCards();
    }
  }

  function handleControlChanged(changes: Record<string, unknown>): void {
    // Merge changes into config and refresh
    Object.assign(initialState.config.card_selection, changes);
    refreshCards();
  }

  async function refreshCards(): Promise<void> {
    try {
      const result = await startAsyncOp(
        "refresh_cards",
        {
          strategy: initialState.config.card_selection.strategy,
          days_back: initialState.config.card_selection.days_back,
          suspended: initialState.config.card_selection.suspended,
          limit: currentLimit,
        },
      ) as CardsRefreshResult;

      cards = result.cards;
      removedCardIds = new Set();

      // In hobo mode, regenerate prompt with new cards
      if (initialState.hobo_mode.active && hoboModeRef) {
        hoboModeRef.regeneratePrompt();
      }
    } catch (e) {
      logger.error("Failed to refresh cards", e);
    }
  }

  onMount(() => {
    registerCallbacks({
      onAsyncProgress: handleAsyncProgress,
      onAsyncDone: handleAsyncDone,
    });
    logger.info("Story UI mounted", { version: initialState.version });
  });
</script>

<div class="min-h-screen bg-white p-4 text-gray-900 dark:bg-gray-900 dark:text-gray-100">
  <Header />

  <UnmappedWarning unmappedNoteTypes={initialState.unmapped_note_types} />

  <CardControls
    config={initialState.config.card_selection}
    fsrsEnabled={initialState.fsrs_enabled}
    limit={currentLimit}
    {viewMode}
    cardCount={visibleCards.length}
    onControlChanged={handleControlChanged}
    onLimitChanged={handleLimitChanged}
    onViewModeToggle={handleViewModeToggle}
  />

  <CardList
    cards={visibleCards}
    {viewMode}
    onremove={handleRemoveCard}
    onbrowse={handleBrowse}
  />

  {#if initialState.hobo_mode.active}
    <HoboMode
      bind:this={hoboModeRef}
      hoboState={initialState.hobo_mode}
      {getVisibleCardIds}
    />
  {:else}
    <NormalMode
      cards={visibleCards}
      tweaks={initialState.tweaks}
      config={initialState.config}
      {getVisibleCardIds}
    />
  {/if}
</div>
