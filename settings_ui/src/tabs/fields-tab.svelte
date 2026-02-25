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
    const results = await Promise.allSettled(
      noteTypes.map((nt) =>
        startAsyncOp("auto_map_field", { model_id: nt.id, llm_config: llm }),
      ),
    );
    results.forEach((r, i) => {
      if (r.status === "fulfilled") {
        const fulfilled = r as PromiseFulfilledResult<unknown>;
        const result = fulfilled.value as AutoMapResult;
        if (result.mapping) {
          const key = String(noteTypes[i]!.id);
          localMappings = { ...localMappings, [key]: result.mapping };
        }
      }
    });
    onchange({ ...localMappings });
    mapAllPending = false;
  }
</script>

<div class="fields-tab">
  <p class="description">
    Map each Note Type's fields to the three roles used on the congrats screen.
    A Note Type is only shown if all three fields are mapped.
  </p>

  <button class="btn-map-all" disabled={mapAllPending} onclick={handleMapAll}>
    Map all fields automatically
  </button>

  <div class="note-types">
    {#each noteTypes as nt (nt.id)}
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

  .note-types {
    display: flex;
    flex-direction: column;
  }
</style>
