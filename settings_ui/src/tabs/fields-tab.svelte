<script lang="ts">
  import { untrack } from "svelte";
  import type { FieldMapping, LlmConfig, NoteType } from "$lib/types.js";
  import { startAsyncOp } from "$lib/async-jobs.js";
  import NoteTypeMapping from "../components/note-type-mapping.svelte";

  interface AutoMapResult {
    mapping: FieldMapping | null;
    not_language: boolean;
    error: string | null;
  }

  interface Props {
    noteTypes: NoteType[];
    mappings: Record<string, FieldMapping>;
    llm: LlmConfig;
    onchange: (mappings: Record<string, FieldMapping>) => void;
  }

  let { noteTypes, mappings, llm, onchange }: Props = $props();

  let localMappings = $state<Record<string, FieldMapping>>(untrack(() => ({ ...mappings })));
  let mapAllPending = $state(false);
  let mapAllErrors = $state<string[]>([]);
  let searchQuery = $state("");
  let noteTypeOnly = $state(false);

  let filteredNoteTypes = $derived(
    searchQuery.trim() === ""
      ? noteTypes
      : noteTypes.filter((nt) => {
          const q = searchQuery.toLowerCase();
          if (nt.name.toLowerCase().includes(q)) return true;
          if (noteTypeOnly) return false;
          return nt.fields.some((f) => f.toLowerCase().includes(q));
        }),
  );

  function handleMappingChange(modelId: number, mapping: FieldMapping | null): void {
    const key = String(modelId);
    if (mapping === null) {
      const { [key]: _removed, ...rest } = localMappings;
      localMappings = rest;
    } else {
      localMappings = { ...localMappings, [key]: mapping };
    }
    onchange({ ...localMappings });
  }

  async function handleMapAll(): Promise<void> {
    mapAllPending = true;
    mapAllErrors = [];
    const results = await Promise.allSettled(
      noteTypes.map((nt) =>
        startAsyncOp("auto_map_field", { model_id: nt.id, llm_config: llm }),
      ),
    );
    const errors: string[] = [];
    results.forEach((r, i) => {
      if (r.status === "fulfilled") {
        const result = (r as PromiseFulfilledResult<unknown>).value as AutoMapResult;
        if (result.error) {
          errors.push(result.error);
        } else if (result.mapping) {
          const key = String(noteTypes[i]!.id);
          localMappings = { ...localMappings, [key]: result.mapping };
        }
      } else {
        errors.push((r as PromiseRejectedResult).reason?.message ?? "Unknown error");
      }
    });
    // Deduplicate — all note types typically fail with the same error (e.g., bad API key)
    mapAllErrors = [...new Set(errors)];
    onchange({ ...localMappings });
    mapAllPending = false;
  }
</script>

<div class="fields-tab">
  <p class="description">
    Map each Note Type's fields to the three roles used on the congrats screen.
    A Note Type is only shown if all three fields are mapped.
  </p>

  <div class="search-row">
    <input
      class="search-input"
      type="text"
      aria-label="Search note types"
      placeholder="Search note types..."
      value={searchQuery}
      oninput={(e) => (searchQuery = e.currentTarget.value)}
    />
    <label class="note-type-only">
      <input
        type="checkbox"
        checked={noteTypeOnly}
        onchange={(e) => (noteTypeOnly = e.currentTarget.checked)}
      />
      Search by note type only
    </label>
  </div>

  <button class="btn-map-all" disabled={mapAllPending} onclick={handleMapAll}>
    Map all fields automatically
  </button>

  {#if mapAllErrors.length > 0}
    <p class="map-all-error">{mapAllErrors[0]}</p>
  {/if}

  <div class="note-types">
    {#each filteredNoteTypes as nt (nt.id)}
      <NoteTypeMapping
        noteType={nt}
        mapping={localMappings[String(nt.id)] ?? null}
        {llm}
        onMappingChange={handleMappingChange}
      />
    {/each}
  </div>
</div>

<style>
  .fields-tab {
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  .description {
    font-size: 13px;
    color: #555;
    margin: 0;
  }

  .btn-map-all {
    align-self: flex-start;
    padding: 6px 16px;
    border: 1px solid #ccc;
    border-radius: 4px;
    background: white;
    cursor: pointer;
    font-size: 13px;
  }

  .btn-map-all:hover:not(:disabled) {
    background: #f0f0f0;
  }

  .btn-map-all:disabled {
    opacity: 0.6;
    cursor: not-allowed;
  }

  .search-row {
    display: flex;
    align-items: center;
    gap: 12px;
  }

  .search-input {
    flex: 1;
    padding: 6px 8px;
    border: 1px solid #ccc;
    border-radius: 4px;
    font-size: 13px;
  }

  .search-input:focus {
    border-color: #0066cc;
    box-shadow: 0 0 0 2px rgba(0, 102, 204, 0.2);
    outline: none;
  }

  .note-type-only {
    display: flex;
    align-items: center;
    gap: 4px;
    font-size: 13px;
    white-space: nowrap;
    cursor: pointer;
  }

  .map-all-error {
    margin: 0;
    font-size: 12px;
    color: #c0392b;
  }

  .note-types {
    display: flex;
    flex-direction: column;
  }
</style>
