<script lang="ts">
  import { untrack } from "svelte";
  import type { AsyncJobStatus, FieldMapping, LlmConfig, NoteType } from "$lib/types.js";
  import { startAsyncOp } from "$lib/async-jobs.js";
  import AsyncStatus from "./async-status.svelte";

  const NOT_MAPPED = "(not mapped)";

  interface AutoMapResult {
    mapping: FieldMapping | null;
    not_language: boolean;
    error: string | null;
  }

  interface Props {
    noteType: NoteType;
    mapping: FieldMapping | null;
    llm: LlmConfig;
    onMappingChange: (modelId: number, mapping: FieldMapping | null) => void;
  }

  let { noteType, mapping, llm, onMappingChange }: Props = $props();

  // Snapshot initial prop values — local state is managed independently of prop changes
  let targetWord = $state(untrack(() => mapping?.target_word ?? NOT_MAPPED));
  let definition = $state(untrack(() => mapping?.definition ?? NOT_MAPPED));
  let targetSentence = $state(untrack(() => mapping?.target_sentence ?? NOT_MAPPED));

  // Sync from prop when a complete mapping is provided externally (e.g. map-all in parent)
  $effect(() => {
    if (mapping !== null) {
      targetWord = mapping.target_word ?? NOT_MAPPED;
      definition = mapping.definition ?? NOT_MAPPED;
      targetSentence = mapping.target_sentence ?? NOT_MAPPED;
    }
  });

  let detectStatus = $state<AsyncJobStatus>("idle");
  let detectMessage = $state("");
  let detectResult = $state("");
  let detectError = $state("");

  function emitMapping(): void {
    if (
      targetWord === NOT_MAPPED ||
      definition === NOT_MAPPED ||
      targetSentence === NOT_MAPPED
    ) {
      onMappingChange(noteType.id, null);
      return;
    }
    onMappingChange(noteType.id, {
      target_word: targetWord,
      definition,
      target_sentence: targetSentence,
    });
  }

  async function handleAutoDetect(): Promise<void> {
    detectStatus = "pending";
    detectMessage = "Detecting…";
    detectResult = "";
    detectError = "";
    try {
      const result = (await startAsyncOp("auto_map_field", {
        model_id: noteType.id,
        llm_config: llm,
      })) as AutoMapResult;

      if (result.error) {
        detectStatus = "error";
        detectError = result.error;
      } else if (result.not_language) {
        detectStatus = "done";
        detectResult = "Skipped — not a language note type";
      } else if (result.mapping) {
        targetWord = result.mapping.target_word;
        definition = result.mapping.definition;
        targetSentence = result.mapping.target_sentence;
        detectStatus = "done";
        detectResult = "Fields detected";
        emitMapping();
      } else {
        detectStatus = "error";
        detectError = "No mapping returned";
      }
    } catch (e) {
      detectStatus = "error";
      detectError = e instanceof Error ? e.message : "Unknown error";
    }
  }
</script>

<div class="note-type-group">
  <h3 class="note-type-name">{noteType.name}</h3>
  <div class="field-rows">
    <div class="field-row">
      <label for="tw-{noteType.id}">Target Word</label>
      <select
        id="tw-{noteType.id}"
        value={targetWord}
        onchange={(e) => {
          targetWord = e.currentTarget.value;
          emitMapping();
        }}
      >
        <option value={NOT_MAPPED}>{NOT_MAPPED}</option>
        {#each noteType.fields as field}
          <option value={field}>{field}</option>
        {/each}
      </select>
    </div>
    <div class="field-row">
      <label for="def-{noteType.id}">Definition</label>
      <select
        id="def-{noteType.id}"
        value={definition}
        onchange={(e) => {
          definition = e.currentTarget.value;
          emitMapping();
        }}
      >
        <option value={NOT_MAPPED}>{NOT_MAPPED}</option>
        {#each noteType.fields as field}
          <option value={field}>{field}</option>
        {/each}
      </select>
    </div>
    <div class="field-row">
      <label for="sent-{noteType.id}">Sentence</label>
      <select
        id="sent-{noteType.id}"
        value={targetSentence}
        onchange={(e) => {
          targetSentence = e.currentTarget.value;
          emitMapping();
        }}
      >
        <option value={NOT_MAPPED}>{NOT_MAPPED}</option>
        {#each noteType.fields as field}
          <option value={field}>{field}</option>
        {/each}
      </select>
    </div>
  </div>
  <div class="detect-row">
    <button
      class="btn-detect"
      disabled={detectStatus === "pending"}
      onclick={handleAutoDetect}
    >
      Auto-detect
    </button>
    <AsyncStatus
      status={detectStatus}
      message={detectMessage}
      result={detectResult}
      error={detectError}
    />
  </div>
</div>

<style>
  .note-type-group {
    border: 1px solid #ddd;
    border-radius: 4px;
    padding: 12px;
    margin-bottom: 12px;
  }

  .note-type-name {
    margin: 0 0 10px 0;
    font-size: 14px;
    font-weight: 600;
  }

  .field-rows {
    display: flex;
    flex-direction: column;
    gap: 8px;
    margin-bottom: 10px;
  }

  .field-row {
    display: flex;
    align-items: center;
    gap: 8px;
  }

  .field-row label {
    width: 100px;
    font-size: 13px;
    flex-shrink: 0;
  }

  .field-row select {
    flex: 1;
    padding: 4px 6px;
    border: 1px solid #ccc;
    border-radius: 3px;
    font-size: 13px;
  }

  .detect-row {
    display: flex;
    align-items: center;
    gap: 8px;
  }

  .btn-detect {
    padding: 4px 12px;
    border: 1px solid #ccc;
    border-radius: 4px;
    background: white;
    cursor: pointer;
    font-size: 13px;
  }

  .btn-detect:hover:not(:disabled) {
    background: #f0f0f0;
  }

  .btn-detect:disabled {
    opacity: 0.6;
    cursor: not-allowed;
  }
</style>
