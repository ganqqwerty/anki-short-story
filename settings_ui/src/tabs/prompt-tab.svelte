<script lang="ts">
  import type {
    PreviewResultPayload,
    PromptCardField,
    PromptVariable,
    ValidationResultPayload,
  } from "$lib/types.js";
  import { promptSaveState } from "$lib/bridge.js";
  import { debounce } from "$lib/utils.js";
  import TemplateEditor from "./template-editor.svelte";
  import VariablesEditor from "./variables-editor.svelte";

  interface Props {
    template: string;
    promptCardFields: PromptCardField[];
    annotatedMode: boolean;
    targetLanguage: string;
    translationLanguage: string;
    variables: PromptVariable[];
    validationResult: ValidationResultPayload | null;
    previewResult: PreviewResultPayload | null;
    onTemplateChange: (template: string) => void;
    onLanguageChange: (state: {
      targetLanguage: string;
      translationLanguage: string;
    }) => void;
    onPromptCardFieldsChange: (fields: PromptCardField[]) => void;
    onVariablesChange: (variables: PromptVariable[]) => void;
  }

  let {
    template,
    promptCardFields,
    annotatedMode,
    targetLanguage,
    translationLanguage,
    variables,
    validationResult,
    previewResult,
    onTemplateChange,
    onLanguageChange,
    onPromptCardFieldsChange,
    onVariablesChange,
  }: Props = $props();

  // Fire-and-forget debounced state sync to Python
  const debouncedSave = debounce((...args: unknown[]) => {
    const [t, v] = args as [string, PromptVariable[]];
    promptSaveState(t, v);
  }, 300);

  function handleTemplateChange(newTemplate: string): void {
    onTemplateChange(newTemplate);
    debouncedSave(newTemplate, variables);
  }

  function handleVariablesChange(newVariables: PromptVariable[]): void {
    onVariablesChange(newVariables);
    debouncedSave(template, newVariables);
  }

  function handleTargetLanguage(event: Event): void {
    onLanguageChange({
      targetLanguage: (event.currentTarget as HTMLInputElement).value,
      translationLanguage,
    });
  }

  function handleTranslationLanguage(event: Event): void {
    onLanguageChange({
      targetLanguage,
      translationLanguage: (event.currentTarget as HTMLInputElement).value,
    });
  }
</script>

<div class="container">
  <div class="language-settings">
    <div class="field">
      <label for="prompt-target-language">Story language:</label>
      <input
        id="prompt-target-language"
        type="text"
        data-target-language
        value={targetLanguage}
        oninput={handleTargetLanguage}
        placeholder="e.g., German, Spanish, French"
      />
      <p class="help-text">
        Available in templates as <code>&#123;&#123; target_language &#125;&#125;</code>. Required for story
        generation and Hobo prompt generation.
      </p>
    </div>

    <div class="field">
      <label for="prompt-translation-language">Translation language:</label>
      <input
        id="prompt-translation-language"
        type="text"
        data-translation-language
        value={translationLanguage}
        oninput={handleTranslationLanguage}
        placeholder="e.g., English, Russian"
      />
      <p class="help-text">
        Available in templates as <code>&#123;&#123; translation_language &#125;&#125;</code>. Required for
        story generation and Hobo prompt generation.
      </p>
    </div>
  </div>

  <TemplateEditor
    {template}
    {promptCardFields}
    {annotatedMode}
    {targetLanguage}
    {translationLanguage}
    {variables}
    {validationResult}
    {previewResult}
    onTemplateChange={handleTemplateChange}
    onPromptCardFieldsChange={onPromptCardFieldsChange}
  />
  <VariablesEditor
    {variables}
    templateText={template}
    onChange={handleVariablesChange}
  />
</div>

<style>
  .container {
    display: flex;
    flex-direction: column;
    gap: 12px;
    padding: 8px;
  }

  .language-settings {
    display: grid;
    gap: 12px;
  }

  .field {
    display: flex;
    flex-direction: column;
    gap: 4px;
    max-width: 480px;
  }

  .field label {
    font-size: 13px;
    font-weight: 500;
    color: #333;
  }

  .field input {
    padding: 6px 8px;
    border: 1px solid #ccc;
    border-radius: 4px;
    font-size: 13px;
  }

  .help-text {
    font-size: 11px;
    color: #666;
    margin: 0;
    line-height: 1.4;
  }
</style>
