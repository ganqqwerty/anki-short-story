<script lang="ts">
  import type { PromptVariable } from "$lib/types.js";

  interface Props {
    visible: boolean;
    promptText: string | null;
    variableChoices: Record<string, string>;
    variables: PromptVariable[];
    error: string | null;
  }

  let {
    visible = false,
    promptText = null,
    variableChoices = {},
    variables = [],
    error = null,
  }: Props = $props();

  const choiceEntries = $derived.by(() => {
    const activeVariableNames = new Set(
      variables.filter((variable) => variable.use_in_prompt).map((variable) => variable.name),
    );

    return Object.entries(variableChoices).filter(([name]) => activeVariableNames.has(name));
  });
</script>

{#if visible}
  <div class="preview-panel">
    <div class="preview-header">Final Prompt Preview</div>
    {#if error}
      <div class="preview-error">{error}</div>
    {:else if promptText !== null}
      {#if choiceEntries.length > 0}
        <div class="choices">
          <strong>Chosen values for this preview:</strong>
          {#each choiceEntries as [name, value]}
            <span class="choice">{name} = <em>{value}</em></span>
          {/each}
        </div>
      {/if}
      <pre class="prompt-text">{promptText}</pre>
    {:else}
      <div class="placeholder">Click Preview to render the prompt.</div>
    {/if}
  </div>
{/if}

<style>
  .preview-panel {
    border: 1px solid #ccc;
    border-radius: 4px;
    padding: 12px;
    background: #fafafa;
    margin-top: 8px;
  }
  .preview-header {
    font-weight: bold;
    margin-bottom: 8px;
    font-size: 13px;
  }
  .preview-error {
    color: red;
    font-size: 13px;
  }
  .choices {
    font-size: 12px;
    margin-bottom: 8px;
    color: #555;
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
  }
  .choice {
    background: #e8f0fe;
    border-radius: 3px;
    padding: 2px 6px;
  }
  .prompt-text {
    white-space: pre-wrap;
    word-break: break-word;
    font-size: 12px;
    margin: 0;
    padding: 8px;
    background: white;
    border: 1px solid #e0e0e0;
    border-radius: 3px;
  }
  .placeholder {
    color: #999;
    font-size: 13px;
  }
</style>
