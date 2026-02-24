<script lang="ts">
  import type { PreviewResultPayload, PromptVariable, ValidationResultPayload } from "$lib/types.js";
  import { promptPreview, promptResetDefaults, promptValidate } from "$lib/bridge.js";
  import PreviewPanel from "./preview-panel.svelte";

  interface Props {
    template: string;
    variables: PromptVariable[];
    validationResult: ValidationResultPayload | null;
    previewResult: PreviewResultPayload | null;
    onTemplateChange: (newTemplate: string) => void;
  }

  let {
    template = "",
    variables = [],
    validationResult = null,
    previewResult = null,
    onTemplateChange,
  }: Props = $props();

  let showPreview = $state(false);

  function handleInput(event: Event): void {
    onTemplateChange((event.currentTarget as HTMLTextAreaElement).value);
  }

  function handleValidate(): void {
    promptValidate(template, variables);
  }

  function handlePreview(): void {
    promptPreview(template, variables);
    showPreview = true;
  }

  function handleResetAll(): void {
    promptResetDefaults();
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
  <label class="label" for="template-textarea">Prompt Template (Jinja2):</label>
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

  <PreviewPanel
    visible={showPreview}
    promptText={previewText}
    variableChoices={previewChoices}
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
</style>
