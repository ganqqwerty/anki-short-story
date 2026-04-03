<script lang="ts">
  import { untrack } from "svelte";

  export interface AnnotatedTabState {
    annotatedMode: boolean;
    targetLanguage: string;
    translationLanguage: string;
    tooltipTrigger: "click" | "modifier_hover";
  }

  interface Props {
    annotatedMode: boolean;
    targetLanguage: string;
    translationLanguage: string;
    tooltipTrigger: "click" | "modifier_hover";
    providerSupportsStructuredOutput: boolean;
    onchange: (state: AnnotatedTabState) => void;
  }

  let {
    annotatedMode,
    targetLanguage,
    translationLanguage,
    tooltipTrigger,
    providerSupportsStructuredOutput,
    onchange,
  }: Props = $props();

  let enabled = $state(untrack(() => annotatedMode));
  let targetLang = $state(untrack(() => targetLanguage));
  let transLang = $state(untrack(() => translationLanguage));
  let trigger = $state(untrack(() => tooltipTrigger));

  $effect(() => {
    enabled = annotatedMode;
  });

  $effect(() => {
    targetLang = targetLanguage;
  });

  $effect(() => {
    transLang = translationLanguage;
  });

  $effect(() => {
    trigger = tooltipTrigger;
  });

  // When provider switches to unsupported, auto-disable annotated mode
  $effect(() => {
    if (!providerSupportsStructuredOutput && enabled) {
      enabled = false;
      emitChange();
    }
  });

  function emitChange(): void {
    onchange({
      annotatedMode: enabled,
      targetLanguage: targetLang,
      translationLanguage: transLang,
      tooltipTrigger: trigger,
    });
  }

  function handleToggle(): void {
    enabled = !enabled;
    emitChange();
  }

  function handleTargetLang(e: Event): void {
    targetLang = (e.currentTarget as HTMLInputElement).value;
    emitChange();
  }

  function handleTransLang(e: Event): void {
    transLang = (e.currentTarget as HTMLInputElement).value;
    emitChange();
  }

  function handleTrigger(e: Event): void {
    trigger = (e.currentTarget as HTMLSelectElement).value as "click" | "modifier_hover";
    emitChange();
  }
</script>

<div class="annotated-tab">
  <h3 class="section-title">Annotated Mode</h3>

  <label class="checkbox-row">
    <input
      type="checkbox"
      data-annotated-toggle
      checked={enabled}
      disabled={!providerSupportsStructuredOutput}
      onchange={handleToggle}
    />
    Enable annotated mode (interactive word-level annotations)
  </label>

  {#if !providerSupportsStructuredOutput}
    <div class="notification" data-provider-notification>
      Annotated mode requires a structured-output-capable provider (OpenAI, Gemini, or Local).
      Switch your AI provider in the AI services tab.
    </div>
  {/if}

  <div class="field">
    <label for="target-language">Story language:</label>
    <input
      id="target-language"
      type="text"
      data-target-language
      value={targetLang}
      oninput={handleTargetLang}
      placeholder="e.g., German, Spanish, French"
    />
    <p class="help-text">The language the story is written in.</p>
  </div>

  <div class="field">
    <label for="translation-language">Translation language:</label>
    <input
      id="translation-language"
      type="text"
      data-translation-language
      value={transLang}
      oninput={handleTransLang}
      placeholder="e.g., English, Russian"
    />
    <p class="help-text">Your native language for word/sentence translations.</p>
  </div>

  <div class="field">
    <label for="tooltip-trigger">Tooltip trigger:</label>
    <select
      id="tooltip-trigger"
      data-tooltip-trigger
      value={trigger}
      onchange={handleTrigger}
    >
      <option value="click">Click</option>
      <option value="modifier_hover">Shift + Hover</option>
    </select>
    <p class="help-text">How word tooltips are opened in annotated mode.</p>
  </div>
</div>

<style>
  .annotated-tab {
    display: flex;
    flex-direction: column;
    gap: 16px;
    max-width: 600px;
  }

  .section-title {
    font-size: 15px;
    font-weight: 600;
    margin: 0;
  }

  .checkbox-row {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 13px;
    cursor: pointer;
  }

  .notification {
    background: #fff3cd;
    border: 1px solid #ffc107;
    border-radius: 4px;
    padding: 8px 12px;
    font-size: 12px;
    color: #856404;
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

  .field input,
  .field select {
    padding: 6px 8px;
    border: 1px solid #ccc;
    border-radius: 4px;
    font-size: 13px;
    max-width: 300px;
  }

  .help-text {
    font-size: 11px;
    color: #666;
    margin: 0;
  }
</style>
