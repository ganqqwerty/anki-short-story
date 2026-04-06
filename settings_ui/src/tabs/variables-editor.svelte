<script lang="ts">
  import type { PromptVariable } from "$lib/types.js";
  import VariableList from "./variable-list.svelte";
  import VariableValues from "./variable-values.svelte";

  interface Props {
    variables: PromptVariable[];
    templateText: string;
    onChange: (newVariables: PromptVariable[]) => void;
  }

  let { variables = [], templateText = "", onChange }: Props = $props();

  let selectedIndex = $state<number | null>(null);
  let showDeleteConfirm = $state(false);
  let deleteTargetIndex = $state<number | null>(null);

  function handleAdd(): void {
    const newVar: PromptVariable = {
      name: "New Variable",
      values: [""],
      use_in_prompt: false,
    };
    const updated = [...variables, newVar];
    selectedIndex = updated.length - 1;
    onChange(updated);
  }

  function handleSelect(index: number): void {
    selectedIndex = index;
  }

  function handleRename(index: number, newName: string): void {
    const updated = variables.map((v, i) =>
      i === index ? { ...v, name: newName } : v,
    );
    onChange(updated);
  }

  function handleDelete(index: number): void {
    const varName = variables[index]?.name ?? "";
    const referencedInTemplate =
      templateText.includes(`{{ ${varName} }}`) ||
      templateText.includes(`{{${varName}}}`) ||
      templateText.includes(varName);

    if (referencedInTemplate) {
      deleteTargetIndex = index;
      showDeleteConfirm = true;
    } else {
      confirmDelete(index);
    }
  }

  function confirmDelete(index: number): void {
    const updated = variables.filter((_, i) => i !== index);
    if (selectedIndex === index) {
      selectedIndex = null;
    } else if (selectedIndex !== null && selectedIndex > index) {
      selectedIndex = selectedIndex - 1;
    }
    showDeleteConfirm = false;
    deleteTargetIndex = null;
    onChange(updated);
  }

  function cancelDelete(): void {
    showDeleteConfirm = false;
    deleteTargetIndex = null;
  }

  function handleValuesChange(newValues: string[]): void {
    if (selectedIndex === null) return;
    const updated = variables.map((v, i) =>
      i === selectedIndex ? { ...v, values: newValues } : v,
    );
    onChange(updated);
  }

  function handleUseInPromptChange(index: number, checked: boolean): void {
    const updated = variables.map((v, i) =>
      i === index ? { ...v, use_in_prompt: checked } : v,
    );
    onChange(updated);
  }

  const selectedValues = $derived(
    selectedIndex !== null && variables[selectedIndex]
      ? variables[selectedIndex]!.values
      : [],
  );
</script>

<div class="variables-editor">
  <div class="left-panel">
    <VariableList
      {variables}
      {selectedIndex}
      onSelect={handleSelect}
      onAdd={handleAdd}
      onRename={handleRename}
      onDelete={handleDelete}
      onToggleUseInPrompt={handleUseInPromptChange}
    />
  </div>

  <div class="right-panel">
    {#if selectedIndex !== null && variables[selectedIndex]}
      <div class="right-header">
        Values for <strong>{variables[selectedIndex]!.name}</strong>
      </div>
      <VariableValues
        values={selectedValues}
        onChange={handleValuesChange}
      />
    {:else}
      <div class="placeholder">Select a variable to edit its values.</div>
    {/if}
  </div>
</div>

{#if showDeleteConfirm}
  <div class="confirm-overlay">
    <div class="confirm-dialog">
      <p>
        The variable <strong>{deleteTargetIndex !== null ? (variables[deleteTargetIndex]?.name ?? "") : ""}</strong>
        appears to be referenced in the template. Delete it anyway?
      </p>
      <div class="confirm-buttons">
        <button onclick={() => deleteTargetIndex !== null && confirmDelete(deleteTargetIndex)}>Delete</button>
        <button onclick={cancelDelete}>Cancel</button>
      </div>
    </div>
  </div>
{/if}

<style>
  .variables-editor {
    display: flex;
    gap: 12px;
    min-height: 200px;
  }
  .left-panel {
    flex: 0 0 180px;
    overflow-y: auto;
  }
  .right-panel {
    flex: 1;
    overflow-y: auto;
  }
  .right-header {
    font-size: 13px;
    margin-bottom: 6px;
    color: #555;
  }
  .placeholder {
    color: #999;
    font-size: 13px;
    padding: 8px;
  }
  .confirm-overlay {
    position: fixed;
    inset: 0;
    background: rgba(0, 0, 0, 0.3);
    display: flex;
    align-items: center;
    justify-content: center;
    z-index: 2000;
  }
  .confirm-dialog {
    background: white;
    padding: 20px;
    border-radius: 6px;
    box-shadow: 0 4px 20px rgba(0, 0, 0, 0.3);
    max-width: 400px;
  }
  .confirm-buttons {
    display: flex;
    gap: 8px;
    justify-content: flex-end;
  }
  .confirm-buttons button {
    padding: 6px 16px;
    cursor: pointer;
  }
</style>
