<script lang="ts">
  import { tick } from "svelte";

  interface Props {
    values: string[];
    maxCount?: number;
    onChange: (newValues: string[]) => void;
  }

  type RowOrigin = "committed" | "draft";

  interface ValueRow {
    id: number;
    value: string;
    origin: RowOrigin;
  }

  const EMPTY_VALUES_ERROR = "At least one non-empty value is required.";

  let { values = [], maxCount = 100, onChange }: Props = $props();

  let rows = $state<ValueRow[]>([]);
  let error = $state("");
  let nextRowId = 0;
  let inputElements = $state<Array<HTMLInputElement | null>>([]);
  let pendingDeleteRowId: number | null = null;

  function buildRows(source: string[], origin: RowOrigin): ValueRow[] {
    return source.map((value) => ({
      id: nextRowId++,
      value,
      origin,
    }));
  }

  function resetFromValues(source: string[]): void {
    rows = buildRows(source, "committed");
    inputElements = [];
    error = "";
    pendingDeleteRowId = null;
  }

  function normalize(source: ValueRow[]): string[] {
    return source
      .map((row) => row.value.trim())
      .filter((value) => value !== "");
  }

  function arraysEqual(left: string[], right: string[]): boolean {
    return left.length === right.length && left.every((value, index) => value === right[index]);
  }

  function commitRows(nextRows: ValueRow[]): void {
    const normalized = normalize(nextRows);

    if (normalized.length === 0) {
      error = EMPTY_VALUES_ERROR;
      rows = nextRows;
      return;
    }

    error = "";
    rows = buildRows(normalized, "committed");

    if (!arraysEqual(normalized, values)) {
      onChange(normalized);
    }
  }

  function commit(): void {
    commitRows(rows);
  }

  function committedRowCount(): number {
    return rows.filter((row) => row.origin === "committed").length;
  }

  function updateRow(rowId: number, value: string): void {
    rows = rows.map((row) => (row.id === rowId ? { ...row, value } : row));
  }

  async function addRow(): Promise<void> {
    if (rows.length >= maxCount) return;

    const rowId = nextRowId++;
    rows = [...rows, { id: rowId, value: "", origin: "draft" }];
    error = "";

    await tick();

    const rowIndex = rows.findIndex((row) => row.id === rowId);
    inputElements[rowIndex]?.focus();
  }

  function handleBlur(rowId: number): void {
    if (pendingDeleteRowId === rowId) {
      return;
    }

    commit();
  }

  function handleKeydown(event: KeyboardEvent): void {
    if (event.key !== "Enter") {
      return;
    }

    event.preventDefault();
    commit();
  }

  function handleDelete(rowId: number): void {
    const row = rows.find((candidate) => candidate.id === rowId);
    pendingDeleteRowId = null;

    if (!row) return;
    if (row.origin === "committed" && committedRowCount() === 1) return;

    const nextRows = rows.filter((candidate) => candidate.id !== rowId);

    if (row.origin === "draft") {
      rows = nextRows;
      error = "";
      return;
    }

    commitRows(nextRows);
  }

  function isDeleteDisabled(row: ValueRow): boolean {
    return row.origin === "committed" && committedRowCount() === 1;
  }

  $effect(() => {
    resetFromValues(values);
  });
</script>

<div class="values-panel">
  {#if error}
    <div class="error">{error}</div>
  {/if}

  {#each rows as row, i (row.id)}
    <div class="value-row">
      <input
        bind:this={inputElements[i]}
        class="value-input"
        type="text"
        aria-label={`Possible value ${i + 1}`}
        value={row.value}
        oninput={(event) => updateRow(row.id, event.currentTarget.value)}
        onblur={() => handleBlur(row.id)}
        onkeydown={handleKeydown}
      />
      <button
        type="button"
        class="delete-btn"
        aria-label={`Delete value ${i + 1}`}
        disabled={isDeleteDisabled(row)}
        onmousedown={() => {
          pendingDeleteRowId = row.id;
        }}
        onclick={() => handleDelete(row.id)}
      >
        Delete
      </button>
    </div>
  {/each}

  <button
    type="button"
    class="add-btn"
    onclick={addRow}
    disabled={rows.length >= maxCount}
  >
    Add Possible Value
  </button>
</div>

<style>
  .values-panel {
    display: flex;
    flex-direction: column;
    gap: 8px;
    padding: 4px;
  }
  .value-row {
    display: flex;
    gap: 8px;
    align-items: center;
  }
  .value-input {
    flex: 1;
    width: 100%;
    padding: 4px 6px;
    border: 1px solid #ccc;
    border-radius: 3px;
    font-size: 13px;
    box-sizing: border-box;
  }
  .add-btn,
  .delete-btn {
    padding: 4px 8px;
    font-size: 13px;
    cursor: pointer;
  }
  .add-btn:disabled,
  .delete-btn:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }
  .error {
    color: red;
    font-size: 12px;
  }
</style>
