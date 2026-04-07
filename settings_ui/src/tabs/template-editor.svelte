<script lang="ts">
  import type {
    PreviewResultPayload,
    PromptCardField,
    PromptVariable,
    ValidationResultPayload,
  } from "$lib/types.js";
  import { promptPreview, promptResetDefaults, promptValidate } from "$lib/bridge.js";
  import PreviewPanel from "./preview-panel.svelte";

  interface Props {
    template: string;
    promptCardFields: PromptCardField[];
    annotatedMode: boolean;
    targetLanguage: string;
    translationLanguage: string;
    variables: PromptVariable[];
    validationResult: ValidationResultPayload | null;
    previewResult: PreviewResultPayload | null;
    onTemplateChange: (newTemplate: string) => void;
    onPromptCardFieldsChange: (fields: PromptCardField[]) => void;
  }

  let {
    template = "",
    promptCardFields = ["word", "sentence"],
    annotatedMode = false,
    targetLanguage = "",
    translationLanguage = "",
    variables = [],
    validationResult = null,
    previewResult = null,
    onTemplateChange,
    onPromptCardFieldsChange,
  }: Props = $props();

  let showPreview = $state(false);
  let localPromptCardFields = $state<PromptCardField[]>([]);
  const CARD_FIELD_OPTIONS: PromptCardField[] = ["word", "definition", "sentence", "again_count"];

  const promptContext = $derived({
    annotatedMode,
    targetLanguage,
    translationLanguage,
    promptCardFields: localPromptCardFields,
  });

  $effect(() => {
    localPromptCardFields = [...promptCardFields];
  });

  function handleInput(event: Event): void {
    onTemplateChange((event.currentTarget as HTMLTextAreaElement).value);
  }

  function handleValidate(): void {
    promptValidate(template, variables, promptContext);
  }

  function handlePreview(): void {
    promptPreview(template, variables, promptContext);
    showPreview = true;
  }

  function handleResetAll(): void {
    promptResetDefaults();
  }

  function handleCardFieldToggle(field: PromptCardField): void {
    const exists = localPromptCardFields.includes(field);
    if (exists && localPromptCardFields.length === 1) {
      return;
    }

    const next = exists
      ? localPromptCardFields.filter((item) => item !== field)
      : [...localPromptCardFields, field];
    localPromptCardFields = next;
    onPromptCardFieldsChange(next);
  }

  const statusText = $derived.by(() => {
    if (!validationResult) return "";
    if (!validationResult.valid) return validationResult.message ?? "Invalid template";
    if (validationResult.warnings && validationResult.warnings.length > 0) {
      return validationResult.warnings.join("; ");
    }
    return "Template is valid";
  });

  const statusColor = $derived.by(() => {
    if (!validationResult) return "";
    if (!validationResult.valid) return "red";
    if (validationResult.warnings && validationResult.warnings.length > 0) return "orange";
    return "green";
  });

  const previewError = $derived(previewResult?.error ?? null);
  const previewText = $derived(previewResult?.prompt_text ?? null);
  const previewChoices = $derived(previewResult?.variable_choices ?? {});
</script>

<div class="template-editor">
  <label class="label" for="template-textarea">Story Instructions (Jinja2):</label>
  <p class="helper">
    Selected cards are inserted automatically at the beginning of the final prompt as XML.
    Active prompt variables are appended automatically after your instructions.
    Preview shows the final assembled prompt with the randomized values chosen for that run.
  </p>
  <textarea
    id="template-textarea"
    class="template-textarea"
    value={template}
    oninput={handleInput}
    rows={8}
  ></textarea>

  <div class="btn-row">
    <button onclick={handleValidate}>Validate</button>
    <button onclick={handlePreview}>Preview</button>
    <button onclick={handleResetAll}>Reset All</button>
    {#if statusText}
      <span class="status" style="color: {statusColor}">{statusText}</span>
    {/if}
  </div>

  <div class="card-fields">
    <div class="label">Fields included in the XML card block:</div>
    <div class="field-grid">
      {#each CARD_FIELD_OPTIONS as field}
        <label class="card-field-option">
          <input
            type="checkbox"
            checked={localPromptCardFields.includes(field)}
            onchange={() => handleCardFieldToggle(field)}
          />
          {field}
        </label>
      {/each}
    </div>
  </div>

  <PreviewPanel
    visible={showPreview}
    promptText={previewText}
    variableChoices={previewChoices}
    {variables}
    error={previewError}
  />
</div>

<style>
  .template-editor {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .label {
    font-size: 13px;
    font-weight: bold;
  }
  .helper {
    margin: 0;
    color: #666;
    font-size: 12px;
    line-height: 1.4;
  }
  .template-textarea {
    width: 100%;
    font-family: monospace;
    font-size: 12px;
    padding: 6px;
    border: 1px solid #ccc;
    border-radius: 3px;
    resize: vertical;
    box-sizing: border-box;
  }
  .btn-row {
    display: flex;
    gap: 8px;
    align-items: center;
  }
  .btn-row button {
    padding: 4px 12px;
    cursor: pointer;
    font-size: 13px;
  }
  .status {
    font-size: 12px;
  }
  .card-fields {
    display: flex;
    flex-direction: column;
    gap: 6px;
    margin-top: 6px;
  }
  .field-grid {
    display: flex;
    flex-wrap: wrap;
    gap: 10px 16px;
  }
  .card-field-option {
    display: flex;
    align-items: center;
    gap: 6px;
    font-size: 12px;
  }
</style>
