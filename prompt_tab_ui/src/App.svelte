<script>
  import { onMount } from "svelte";
  import TemplateEditor from "./TemplateEditor.svelte";
  import VariablesEditor from "./VariablesEditor.svelte";
  import { saveState } from "./bridge.js";

  /** @type {string} */
  let template = $state("");
  /** @type {Array<{name: string, values: string[]}>} */
  let variables = $state([]);

  onMount(() => {
    const initial = window.__INITIAL_STATE__ || {};
    template = initial.template || "";
    variables = initial.variables || [];

    // Register global callbacks for Python responses
    window.onValidationResult = (result) => {
      _validationResult = result;
    };
    window.onPreviewResult = (result) => {
      _previewResult = result;
    };
    window.onDefaultsLoaded = (defaults) => {
      template = defaults.template || "";
      variables = defaults.variables || [];
      debouncedSave();
    };
  });

  let _validationResult = $state(null);
  let _previewResult = $state(null);

  let _saveTimer = null;
  function debouncedSave() {
    if (_saveTimer) clearTimeout(_saveTimer);
    _saveTimer = setTimeout(() => {
      saveState(template, variables);
    }, 300);
  }

  function onTemplateChange(newTemplate) {
    template = newTemplate;
    debouncedSave();
  }

  function onVariablesChange(newVariables) {
    variables = newVariables;
    debouncedSave();
  }
</script>

<div class="container">
  <TemplateEditor
    {template}
    {variables}
    validationResult={_validationResult}
    previewResult={_previewResult}
    onTemplateChange={onTemplateChange}
  />
  <VariablesEditor
    {variables}
    templateText={template}
    onChange={onVariablesChange}
  />
</div>

<style>
  .container {
    display: flex;
    flex-direction: column;
    gap: 12px;
    padding: 8px;
    font-family: sans-serif;
  }
</style>
