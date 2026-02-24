<script lang="ts">
  import { untrack } from "svelte";
  import type { LlmConfig, Tweak } from "$lib/types.js";
  import { startAsyncOp } from "$lib/async-jobs.js";

  interface Props {
    tweaks: Tweak[];
    llm: LlmConfig;
    defaultTweaks: Tweak[];
    onchange: (t: Tweak[]) => void;
  }

  let { tweaks, llm, defaultTweaks, onchange }: Props = $props();

  // Local mutable list — snapshot from props once
  // Explicit copy avoids exactOptionalPropertyTypes spread issues
  let rows = $state<Tweak[]>(untrack(() => tweaks.map((t) => ({ label: t.label, prompt: t.prompt }))));

  // Per-row pending state for "Give me an idea" ops
  let pendingIdea = $state<boolean[]>(untrack(() => tweaks.map(() => false)));

  function emitChange(): void {
    onchange(rows.map((r) => ({ label: r.label, prompt: r.prompt })));
  }

  function handleLabelInput(index: number, e: Event): void {
    const current = rows[index];
    rows[index] = { label: (e.currentTarget as HTMLInputElement).value, prompt: current?.prompt ?? "" };
    emitChange();
  }

  function handlePromptInput(index: number, e: Event): void {
    const current = rows[index];
    rows[index] = { label: current?.label ?? "", prompt: (e.currentTarget as HTMLTextAreaElement).value };
    emitChange();
  }

  function handleAddTweak(): void {
    rows = [...rows, { label: "", prompt: "" }];
    pendingIdea = [...pendingIdea, false];
    emitChange();
  }

  function handleRemove(index: number): void {
    rows = rows.filter((_, i) => i !== index);
    pendingIdea = pendingIdea.filter((_, i) => i !== index);
    emitChange();
  }

  function handleRestoreDefaults(): void {
    rows = defaultTweaks.map((t) => ({ label: t.label, prompt: t.prompt }));
    pendingIdea = defaultTweaks.map(() => false);
    emitChange();
  }

  async function handleGiveIdea(index: number): Promise<void> {
    const existingLabels = rows.map((r) => r.label).filter(Boolean);
    pendingIdea = pendingIdea.map((v, i) => (i === index ? true : v));

    try {
      const result = await startAsyncOp("suggest_tweak", {
        existing_labels: existingLabels,
        llm_config: llm,
      });
      const suggestion = result as { label: string; prompt: string };
      rows = rows.map((r, i) =>
        i === index ? { label: suggestion.label, prompt: suggestion.prompt } : r,
      );
      emitChange();
    } catch {
      // Error shown via button state — no additional UI needed
    } finally {
      pendingIdea = pendingIdea.map((v, i) => (i === index ? false : v));
    }
  }
</script>

<div class="tweaks-tab">
  <div class="rows">
    {#each rows as row, i (i)}
      <div class="tweak-row">
        <div class="row-header">
          <span class="row-num">Tweak {i + 1}</span>
          <button class="remove-btn" onclick={() => handleRemove(i)}>Remove</button>
        </div>

        <div class="field">
          <label for="label-{i}">Button label:</label>
          <input
            id="label-{i}"
            type="text"
            placeholder="Button label"
            value={row.label}
            oninput={(e) => handleLabelInput(i, e)}
          />
        </div>

        <div class="field">
          <label for="prompt-{i}">Prompt:</label>
          <textarea
            id="prompt-{i}"
            rows="3"
            value={row.prompt}
            oninput={(e) => handlePromptInput(i, e)}
          ></textarea>
        </div>

        <div class="idea-row">
          <button
            onclick={() => handleGiveIdea(i)}
            disabled={pendingIdea[i]}
          >
            {pendingIdea[i] ? "Thinking…" : "Give me an idea"}
          </button>
        </div>
      </div>
    {/each}
  </div>

  <div class="toolbar">
    <button onclick={handleAddTweak}>Add Tweak</button>
    <button onclick={handleRestoreDefaults}>Restore Defaults</button>
  </div>
</div>

<style>
  .tweaks-tab {
    display: flex;
    flex-direction: column;
    gap: 12px;
    max-width: 700px;
  }

  .rows {
    display: flex;
    flex-direction: column;
    gap: 12px;
    max-height: 500px;
    overflow-y: auto;
  }

  .tweak-row {
    border: 1px solid #ddd;
    border-radius: 6px;
    padding: 12px;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }

  .row-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
  }

  .row-num {
    font-size: 13px;
    font-weight: 600;
    color: #333;
  }

  .remove-btn {
    padding: 3px 10px;
    border: 1px solid #ccc;
    border-radius: 4px;
    background: white;
    cursor: pointer;
    font-size: 12px;
    color: #666;
  }

  .remove-btn:hover {
    background: #fee2e2;
    border-color: #fca5a5;
    color: #dc2626;
  }

  .field {
    display: flex;
    flex-direction: column;
    gap: 3px;
  }

  .field label {
    font-size: 12px;
    font-weight: 500;
    color: #555;
  }

  .field input,
  .field textarea {
    padding: 5px 8px;
    border: 1px solid #ccc;
    border-radius: 4px;
    font-size: 13px;
    font-family: inherit;
    resize: vertical;
  }

  .field input:focus,
  .field textarea:focus {
    outline: none;
    border-color: #0066cc;
    box-shadow: 0 0 0 2px rgba(0, 102, 204, 0.2);
  }

  .idea-row {
    display: flex;
    align-items: center;
    gap: 8px;
  }

  .idea-row button {
    padding: 4px 12px;
    border: 1px solid #ccc;
    border-radius: 4px;
    background: white;
    cursor: pointer;
    font-size: 12px;
  }

  .idea-row button:hover:not(:disabled) {
    background: #f0f0f0;
  }

  .idea-row button:disabled {
    opacity: 0.6;
    cursor: not-allowed;
  }

  .toolbar {
    display: flex;
    gap: 8px;
    padding-top: 4px;
    border-top: 1px solid #eee;
  }

  .toolbar button {
    padding: 6px 14px;
    border: 1px solid #ccc;
    border-radius: 4px;
    background: white;
    cursor: pointer;
    font-size: 13px;
  }

  .toolbar button:hover {
    background: #f0f0f0;
  }
</style>
