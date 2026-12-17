<script lang="ts">
  import type { AsyncJobStatus, LlmConfig, ProviderMetadata } from "$lib/types.js";
  import { startAsyncOp } from "$lib/async-jobs.js";
  import AsyncStatus from "../components/async-status.svelte";
  import ProviderSelect from "../components/provider-select.svelte";

  interface Props {
    llm: LlmConfig;
    providers: ProviderMetadata[];
    onchange: (llm: LlmConfig) => void;
  }

  let { llm, providers, onchange }: Props = $props();

  // Local state for async test op only
  let testStatus = $state<AsyncJobStatus>("idle");
  let testProgress = $state(0);
  let testMessage = $state("");
  let testResult = $state("");
  let testError = $state("");

  const currentProvider = $derived(providers.find((p) => p.key === llm.provider));

  function handleProviderChange(newKey: string): void {
    const meta = providers.find((p) => p.key === newKey);
    if (meta) onchange({ ...llm, provider: newKey, model: meta.default_model, api_key: "" });
  }

  function handleApiKeyInput(e: Event): void {
    onchange({ ...llm, api_key: (e.currentTarget as HTMLInputElement).value });
  }

  function handleModelInput(e: Event): void {
    onchange({ ...llm, model: (e.currentTarget as HTMLInputElement).value });
  }

  function handleMaxTokensInput(e: Event): void {
    const val = parseInt((e.currentTarget as HTMLInputElement).value, 10);
    if (!isNaN(val) && val > 0) {
      onchange({ ...llm, max_tokens: val });
    }
  }

  function handleMaxPromptTokensInput(e: Event): void {
    const val = parseInt((e.currentTarget as HTMLInputElement).value, 10);
    if (!isNaN(val) && val > 0) {
      onchange({ ...llm, max_prompt_tokens: val });
    }
  }

  async function handleTestApi(): Promise<void> {
    testStatus = "pending";
    testMessage = "Connecting…";
    testProgress = 0;
    testResult = "";
    testError = "";
    try {
      const result = await startAsyncOp(
        "test_api",
        { provider: llm.provider, api_key: llm.api_key, model: llm.model },
        (pct, msg) => {
          testProgress = pct;
          testMessage = msg;
        },
      );
      testStatus = "done";
      testResult = (result as { response: string }).response;
    } catch (e) {
      testStatus = "error";
      testError = e instanceof Error ? e.message : "Unknown error";
    }
  }
</script>

<div class="ai-tab">
  <div class="field">
    <label for="provider-select">Provider:</label>
    <ProviderSelect {providers} value={llm.provider} onchange={handleProviderChange} />
  </div>

  <div class="field">
    <label for="api-key-input">{currentProvider?.api_key_label ?? "API Key:"}</label>
    <input
      id="api-key-input"
      type="password"
      value={llm.api_key}
      oninput={handleApiKeyInput}
    />
  </div>

  {#if currentProvider?.api_key_url || currentProvider?.pricing_url}
    <div class="links">
      {#if currentProvider.api_key_url}
        <a href={currentProvider.api_key_url} target="_blank" rel="noreferrer">Get API key</a>
      {/if}
      {#if currentProvider.api_key_url && currentProvider.pricing_url} | {/if}
      {#if currentProvider.pricing_url}
        <a href={currentProvider.pricing_url} target="_blank" rel="noreferrer">Pricing</a>
      {/if}
    </div>
  {/if}

  <div class="field test-row">
    <button onclick={handleTestApi} disabled={testStatus === "pending"}>
      Test API
    </button>
    <AsyncStatus
      status={testStatus}
      message={testMessage}
      progress={testProgress}
      result={testResult}
      error={testError}
    />
  </div>

  <div class="field">
    <label for="model-input">Model:</label>
    <input
      id="model-input"
      type="text"
      value={llm.model}
      oninput={handleModelInput}
    />
    {#if currentProvider?.models?.length && llm.provider !== "local"}
      <div class="models" aria-label="Suggested models" role="group">
        {#each currentProvider.models as model}
          <button
            type="button"
            aria-pressed={llm.model === model}
            onclick={() => onchange({ ...llm, model })}
          >{model}</button>
        {/each}
      </div>
    {/if}
  </div>

  <div class="field">
    <label for="max-tokens-input">Max completion tokens:</label>
    <input
      id="max-tokens-input"
      type="number"
      min="100"
      step="100"
      value={llm.max_tokens}
      oninput={handleMaxTokensInput}
    />
    <span class="hint">
      Maximum size of the model response. Annotated mode may temporarily raise this
      floor for large structured replies.
    </span>
  </div>

  <div class="field">
    <label for="max-prompt-tokens-input">Max prompt tokens:</label>
    <input
      id="max-prompt-tokens-input"
      type="number"
      min="1000"
      step="1000"
      value={llm.max_prompt_tokens}
      oninput={handleMaxPromptTokensInput}
    />
    <span class="hint">Maximum estimated token count for prompts sent to the LLM.</span>
  </div>
</div>

<style>
  .ai-tab {
    display: flex;
    flex-direction: column;
    gap: 12px;
    max-width: 600px;
  }

  .field {
    display: flex;
    flex-direction: column;
    gap: 4px;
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

  .field input:focus {
    outline: none;
    border-color: #0066cc;
    box-shadow: 0 0 0 2px rgba(0, 102, 204, 0.2);
  }

  .models {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin-top: 3px;
  }

  .models button {
    background: white;
    border: 1px solid #ccc;
    border-radius: 12px;
    color: #333;
    cursor: pointer;
    font-size: 12px;
    padding: 3px 9px;
  }

  .models button:hover, .models button[aria-pressed="true"] {
    background: #eaf3ff;
    border-color: #0066cc;
    color: #0053a6;
  }

  .test-row {
    flex-direction: row;
    align-items: center;
    gap: 8px;
  }

  .test-row button {
    padding: 6px 14px;
    border: 1px solid #ccc;
    border-radius: 4px;
    background: white;
    cursor: pointer;
    font-size: 13px;
  }

  .test-row button:hover:not(:disabled) {
    background: #f0f0f0;
  }

  .test-row button:disabled {
    opacity: 0.6;
    cursor: not-allowed;
  }

  .hint {
    font-size: 11px;
    color: #888;
  }

  .links {
    font-size: 12px;
    color: #555;
  }

  .links a {
    color: #0066cc;
    text-decoration: none;
  }

  .links a:hover {
    text-decoration: underline;
  }
</style>
