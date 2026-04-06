<script lang="ts">
  import type { PromptVariable } from "$lib/types.js";

  interface Props {
    variables: PromptVariable[];
    selectedIndex: number | null;
    maxCount?: number;
    onSelect: (index: number) => void;
    onAdd: () => void;
    onRename: (index: number, newName: string) => void;
    onDelete: (index: number) => void;
    onToggleUseInPrompt: (index: number, checked: boolean) => void;
  }

  let {
    variables = [],
    selectedIndex = null,
    maxCount = 100,
    onSelect,
    onAdd,
    onRename,
    onDelete,
    onToggleUseInPrompt,
  }: Props = $props();

  let renamingIndex = $state<number | null>(null);
  let renameValue = $state("");
  let renameError = $state("");
  let contextMenu = $state<{ index: number; x: number; y: number } | null>(null);

  function startRename(index: number): void {
    renamingIndex = index;
    renameValue = variables[index]?.name ?? "";
    renameError = "";
    contextMenu = null;
  }

  function commitRename(index: number): void {
    const newName = renameValue.trim();
    if (newName === "") {
      renameError = "Name cannot be empty.";
      return;
    }
    if (newName.toLowerCase() === "card") {
      renameError = '"card" is a reserved name.';
      return;
    }
    const isDuplicate = variables.some((v, i) => i !== index && v.name === newName);
    if (isDuplicate) {
      renameError = "Name already exists.";
      return;
    }
    renamingIndex = null;
    renameError = "";
    onRename(index, newName);
  }

  function cancelRename(): void {
    renamingIndex = null;
    renameError = "";
  }

  function showContextMenu(event: MouseEvent, index: number): void {
    event.preventDefault();
    contextMenu = { index, x: event.clientX, y: event.clientY };
  }

  function hideContextMenu(): void {
    contextMenu = null;
  }
</script>

<svelte:window onclick={hideContextMenu} />

<div class="variable-list">
  <button
    class="add-btn"
    onclick={onAdd}
    disabled={variables.length >= maxCount}
  >
    + Add Variable
  </button>

  {#each variables as variable, i}
    <div
      class="chip"
      class:selected={selectedIndex === i}
      onclick={() => onSelect(i)}
      oncontextmenu={(e) => showContextMenu(e, i)}
      role="button"
      tabindex="0"
      onkeydown={(e) => e.key === "Enter" && onSelect(i)}
    >
      {#if renamingIndex === i}
        <input
          class="rename-input"
          type="text"
          bind:value={renameValue}
          onkeydown={(e) => {
            if (e.key === "Enter") commitRename(i);
            if (e.key === "Escape") cancelRename();
            e.stopPropagation();
          }}
          onblur={() => commitRename(i)}
          onclick={(e) => e.stopPropagation()}
        />
        {#if renameError}
          <span class="chip-error">{renameError}</span>
        {/if}
      {:else}
        <div class="chip-content">
          <span class="chip-name">{variable.name}</span>
          <div class="use-toggle">
            <input
              type="checkbox"
              checked={variable.use_in_prompt}
              aria-label={`Use ${variable.name} in prompt`}
              onclick={(e) => e.stopPropagation()}
              onchange={(e) => onToggleUseInPrompt(i, e.currentTarget.checked)}
            />
            <span>Use in prompt</span>
          </div>
        </div>
      {/if}
    </div>
  {/each}
</div>

{#if contextMenu}
  <div
    class="context-menu"
    style="left: {contextMenu.x}px; top: {contextMenu.y}px;"
    role="menu"
  >
    <button
      role="menuitem"
      onclick={() => contextMenu && startRename(contextMenu.index)}
    >Rename</button>
    <button
      role="menuitem"
      onclick={() => { contextMenu && onDelete(contextMenu.index); contextMenu = null; }}
    >Delete</button>
  </div>
{/if}

<style>
  .variable-list {
    display: flex;
    flex-direction: column;
    gap: 4px;
    min-width: 150px;
  }
  .add-btn {
    padding: 4px 8px;
    font-size: 13px;
    cursor: pointer;
    margin-bottom: 4px;
  }
  .add-btn:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }
  .chip {
    padding: 6px 10px;
    border-radius: 4px;
    border: 1px solid #ccc;
    cursor: pointer;
    font-size: 13px;
    background: #f5f5f5;
    user-select: none;
  }
  .chip.selected {
    background: #d0e8ff;
    border-color: #4a90d9;
  }
  .chip:hover {
    background: #e8e8e8;
  }
  .chip.selected:hover {
    background: #bcd9f5;
  }
  .rename-input {
    width: 100%;
    font-size: 13px;
    border: 1px solid #4a90d9;
    padding: 2px 4px;
    border-radius: 2px;
    box-sizing: border-box;
  }
  .chip-content {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .chip-name {
    font-weight: 500;
  }
  .use-toggle {
    display: flex;
    align-items: center;
    gap: 6px;
    font-size: 11px;
    color: #555;
  }
  .chip-error {
    color: red;
    font-size: 11px;
    display: block;
  }
  .context-menu {
    position: fixed;
    background: white;
    border: 1px solid #ccc;
    border-radius: 4px;
    box-shadow: 2px 2px 8px rgba(0, 0, 0, 0.2);
    z-index: 1000;
    display: flex;
    flex-direction: column;
  }
  .context-menu button {
    padding: 6px 16px;
    text-align: left;
    background: none;
    border: none;
    cursor: pointer;
    font-size: 13px;
  }
  .context-menu button:hover {
    background: #f0f0f0;
  }
</style>
