<script lang="ts">
  import { untrack } from "svelte";
  import type { CardSelection } from "$lib/types.js";
  import { startAsyncOp } from "$lib/async-jobs.js";

  export interface ParamsState {
    cardSelection: CardSelection;
    showStoryOnCongrats: boolean;
    debugLogging: boolean;
    clickableWords: boolean;
    alwaysHoboMode: boolean;
    cardViewMode: "compact" | "detailed";
  }

  interface Props {
    cardSelection: CardSelection;
    showStoryOnCongrats: boolean;
    debugLogging: boolean;
    clickableWords: boolean;
    alwaysHoboMode: boolean;
    cardViewMode: "compact" | "detailed";
    logFilePath: string;
    addonDir: string;
    onchange: (p: ParamsState) => void;
  }

  let {
    cardSelection,
    showStoryOnCongrats,
    debugLogging,
    clickableWords,
    alwaysHoboMode,
    cardViewMode,
    logFilePath,
    addonDir,
    onchange,
  }: Props = $props();

  // Local mutable state — snapshot props once
  let limit = $state(untrack(() => cardSelection.limit));
  let daysBack = $state(untrack(() => cardSelection.days_back));
  let randomizeOrder = $state(untrack(() => cardSelection.randomize_order));
  let showOnCongrats = $state(untrack(() => showStoryOnCongrats));
  let debugLog = $state(untrack(() => debugLogging));
  let clickable = $state(untrack(() => clickableWords));
  let hoboMode = $state(untrack(() => alwaysHoboMode));
  let viewMode = $state(untrack(() => cardViewMode));

  let openFolderPending = $state(false);

  function emitChange(): void {
    onchange({
      cardSelection: {
        ...cardSelection,
        limit,
        days_back: daysBack,
        randomize_order: randomizeOrder,
      },
      showStoryOnCongrats: showOnCongrats,
      debugLogging: debugLog,
      clickableWords: clickable,
      alwaysHoboMode: hoboMode,
      cardViewMode: viewMode,
    });
  }

  function handleLimitChange(e: Event): void {
    limit = parseInt((e.currentTarget as HTMLSelectElement).value, 10);
    emitChange();
  }

  function handleDaysBackChange(e: Event): void {
    const val = parseInt((e.currentTarget as HTMLInputElement).value, 10);
    daysBack = isNaN(val) ? 0 : val;
    emitChange();
  }

  function handleShowOnCongratsChange(): void {
    showOnCongrats = !showOnCongrats;
    emitChange();
  }

  function handleRandomizeChange(): void {
    randomizeOrder = !randomizeOrder;
    emitChange();
  }

  function handleClickableChange(): void {
    clickable = !clickable;
    emitChange();
  }

  function handleHoboModeChange(): void {
    hoboMode = !hoboMode;
    emitChange();
  }

  function handleViewModeChange(e: Event): void {
    viewMode = (e.currentTarget as HTMLSelectElement).value as "compact" | "detailed";
    emitChange();
  }

  function handleDebugLogChange(): void {
    debugLog = !debugLog;
    emitChange();
  }

  function handleCopyLogPath(): void {
    navigator.clipboard.writeText(logFilePath).catch(() => {
      // silently ignore clipboard errors in restricted contexts
    });
  }

  async function handleOpenLogFolder(): Promise<void> {
    openFolderPending = true;
    try {
      await startAsyncOp("open_log_folder", { addon_dir: addonDir });
    } finally {
      openFolderPending = false;
    }
  }
</script>

<div class="params-tab">
  <div class="field">
    <label for="limit-select">Number of words to include:</label>
    <select
      id="limit-select"
      aria-label="Number of words to include"
      value={String(limit)}
      onchange={handleLimitChange}
    >
      <option value="5">5</option>
      <option value="10">10</option>
      <option value="15">15</option>
    </select>
  </div>

  <div class="field">
    <label for="days-back-input">
      Days back (0 = today only, 1 = today + yesterday, etc.):
    </label>
    <input
      id="days-back-input"
      type="number"
      min="0"
      value={daysBack}
      oninput={handleDaysBackChange}
    />
  </div>

  <div class="field">
    <label for="view-mode-select">Card display mode in story dialog:</label>
    <select
      id="view-mode-select"
      aria-label="Card display mode"
      value={viewMode}
      onchange={handleViewModeChange}
    >
      <option value="compact">Compact</option>
      <option value="detailed">Detailed</option>
    </select>
  </div>

  <div class="checkboxes">
    <label class="checkbox-row">
      <input
        type="checkbox"
        checked={showOnCongrats}
        onchange={handleShowOnCongratsChange}
      />
      Show story dialog when review session ends
    </label>

    <label class="checkbox-row">
      <input
        type="checkbox"
        checked={randomizeOrder}
        onchange={handleRandomizeChange}
      />
      Send words in random order
    </label>

    <label class="checkbox-row">
      <input
        type="checkbox"
        checked={clickable}
        onchange={handleClickableChange}
      />
      Make vocabulary words clickable in story
    </label>

    <label class="checkbox-row">
      <input
        type="checkbox"
        checked={hoboMode}
        onchange={handleHoboModeChange}
      />
      Always show Hobo Mode (use external LLM)
    </label>

    <label class="checkbox-row">
      <input
        type="checkbox"
        checked={debugLog}
        onchange={handleDebugLogChange}
      />
      Enable debug logging (requires restart)
    </label>
  </div>

  <div class="log-section">
    <p class="help-text">
      Logs are always written to file (at DEBUG level).<br />
      This checkbox only controls console output.<br /><br />
      Log file location:
    </p>
    <code class="log-path">{logFilePath}</code>
    <p class="help-text">Send this file when reporting issues.</p>

    <div class="log-buttons">
      <button onclick={handleCopyLogPath}>Copy Log Path</button>
      <button onclick={handleOpenLogFolder} disabled={openFolderPending}>
        Open Log Folder
      </button>
    </div>
  </div>
</div>

<style>
  .params-tab {
    display: flex;
    flex-direction: column;
    gap: 16px;
    max-width: 600px;
  }

  .field {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }

  .field label {
    font-size: 13px;
    font-weight: 500;
    color: #333;
  }

  .field select,
  .field input[type="number"] {
    padding: 6px 8px;
    border: 1px solid #ccc;
    border-radius: 4px;
    font-size: 13px;
    max-width: 120px;
  }

  .checkboxes {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .checkbox-row {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 13px;
    cursor: pointer;
  }

  .log-section {
    border-top: 1px solid #eee;
    padding-top: 12px;
  }

  .help-text {
    font-size: 12px;
    color: #666;
    margin: 0 0 8px;
  }

  .log-path {
    display: block;
    font-size: 11px;
    background: #f5f5f5;
    padding: 6px 8px;
    border-radius: 4px;
    word-break: break-all;
    margin-bottom: 8px;
  }

  .log-buttons {
    display: flex;
    gap: 8px;
  }

  .log-buttons button {
    padding: 5px 12px;
    border: 1px solid #ccc;
    border-radius: 4px;
    background: white;
    cursor: pointer;
    font-size: 12px;
  }

  .log-buttons button:hover:not(:disabled) {
    background: #f0f0f0;
  }

  .log-buttons button:disabled {
    opacity: 0.6;
    cursor: not-allowed;
  }
</style>
