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
</script>

<div class="container">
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
</style>
