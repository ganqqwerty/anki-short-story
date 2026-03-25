<script lang="ts">
  import { onMount, untrack } from "svelte";
  import type { AsyncJobStatus, TtsConfig, TtsProviderConfig, TtsProviderMetadata, VoiceOption } from "$lib/types.js";
  import { startAsyncOp } from "$lib/async-jobs.js";
  import AsyncStatus from "../components/async-status.svelte";

  interface Props {
    tts: TtsConfig;
    ttsProviders: TtsProviderMetadata[];
    onchange: (t: TtsConfig) => void;
  }

  let { tts, ttsProviders, onchange }: Props = $props();

  // Helper: clone a TtsProviderConfig without using spread
  // (spread breaks exactOptionalPropertyTypes because it widens required fields to optional)
  function _cloneConfig(c: TtsProviderConfig): TtsProviderConfig {
    const result: TtsProviderConfig = { api_key: c.api_key };
    if (c.voice !== undefined) result.voice = c.voice;
    if (c.model !== undefined) result.model = c.model;
    if (c.voice_id !== undefined) result.voice_id = c.voice_id;
    if (c.voice_name !== undefined) result.voice_name = c.voice_name;
    return result;
  }

  function _getConfig(key: string): TtsProviderConfig {
    const c = providerState[key];
    return c ? _cloneConfig(c) : { api_key: "" };
  }

  // Per-provider local state (initialized from props, updated as user edits)
  // untrack() snapshots the prop values once without reactive tracking
  let providerState = $state<Record<string, TtsProviderConfig>>(
    untrack(() => ({
      openai: _cloneConfig(tts.openai),
      elevenlabs: _cloneConfig(tts.elevenlabs),
      gemini: _cloneConfig(tts.gemini),
    })),
  );

  let selectedProvider = $state(untrack(() => tts.provider));
  let autoGenerate = $state(untrack(() => tts.auto_generate ?? true));

  // Voice list for current provider
  let voices = $state<VoiceOption[]>([]);
  let fetchVoicesStatus = $state<AsyncJobStatus>("idle");
  let fetchVoicesError = $state("");

  // Test voice status
  let testVoiceStatus = $state<AsyncJobStatus>("idle");
  let testVoiceMessage = $state("");
  let testVoiceError = $state("");

  const currentProviderMeta = $derived(
    ttsProviders.find((p) => p.key === selectedProvider),
  );

  const currentConfig = $derived(
    selectedProvider ? (_getConfig(selectedProvider)) : { api_key: "" },
  );

  function emitChange(): void {
    onchange({
      provider: selectedProvider,
      auto_generate: autoGenerate,
      openai: _getConfig("openai"),
      elevenlabs: _getConfig("elevenlabs"),
      gemini: _getConfig("gemini"),
    });
  }

  function handleAutoGenerateToggle(e: Event): void {
    autoGenerate = (e.target as HTMLInputElement).checked;
    emitChange();
  }

  function _updateProviderField(
    provider: string,
    updates: { api_key?: string; voice?: string; model?: string; voice_id?: string; voice_name?: string },
  ): void {
    const base = _getConfig(provider);
    if (updates.api_key !== undefined) base.api_key = updates.api_key;
    if (updates.voice !== undefined) base.voice = updates.voice;
    if (updates.model !== undefined) base.model = updates.model;
    if (updates.voice_id !== undefined) base.voice_id = updates.voice_id;
    if (updates.voice_name !== undefined) base.voice_name = updates.voice_name;
    providerState = { ...providerState, [provider]: base };
  }

  function handleProviderChange(e: Event): void {
    selectedProvider = (e.currentTarget as HTMLSelectElement).value;
    voices = [];
    fetchVoicesStatus = "idle";
    fetchVoicesError = "";
    testVoiceStatus = "idle";
    testVoiceError = "";

    if (selectedProvider) {
      fetchVoicesForProvider(selectedProvider);
    }
    emitChange();
  }

  function handleApiKeyInput(e: Event): void {
    const val = (e.currentTarget as HTMLInputElement).value;
    if (!selectedProvider) return;
    _updateProviderField(selectedProvider, { api_key: val });
    emitChange();
  }

  function handleApiKeyBlur(): void {
    if (selectedProvider === "elevenlabs") {
      fetchVoicesForProvider("elevenlabs");
    }
  }

  function handleModelChange(e: Event): void {
    const val = (e.currentTarget as HTMLInputElement).value;
    if (!selectedProvider) return;
    _updateProviderField(selectedProvider, { model: val });
    emitChange();
  }

  function handleVoiceChange(e: Event): void {
    const voiceId = (e.currentTarget as HTMLSelectElement).value;
    if (!selectedProvider) return;
    if (selectedProvider === "elevenlabs") {
      const voiceObj = voices.find((v) => v.id === voiceId);
      _updateProviderField("elevenlabs", {
        voice_id: voiceId,
        voice_name: voiceObj?.name ?? "",
      });
    } else {
      _updateProviderField(selectedProvider, { voice: voiceId });
    }
    emitChange();
  }

  async function fetchVoicesForProvider(provider: string): Promise<void> {
    const cfg = providerState[provider] ?? { api_key: "" };
    const apiKey = cfg.api_key ?? "";

    if (provider === "elevenlabs" && !apiKey) {
      fetchVoicesStatus = "idle";
      return;
    }

    fetchVoicesStatus = "pending";
    fetchVoicesError = "";
    voices = [];

    try {
      const result = await startAsyncOp("fetch_voices", {
        provider,
        api_key: apiKey,
      });
      voices = (result as VoiceOption[]) ?? [];
      fetchVoicesStatus = "done";
    } catch (err) {
      fetchVoicesStatus = "error";
      fetchVoicesError = err instanceof Error ? err.message : "Failed to fetch voices";
    }
  }

  async function handleTestVoice(): Promise<void> {
    if (!selectedProvider) return;
    const cfg = currentConfig;
    const voiceId = selectedProvider === "elevenlabs"
      ? (cfg.voice_id ?? "")
      : (cfg.voice ?? "");

    testVoiceStatus = "pending";
    testVoiceMessage = "Generating audio…";
    testVoiceError = "";

    try {
      await startAsyncOp("test_voice", {
        provider: selectedProvider,
        api_key: cfg.api_key ?? "",
        model: cfg.model ?? "",
        voice: voiceId,
      });
      testVoiceStatus = "done";
      testVoiceMessage = "Playing…";
    } catch (err) {
      testVoiceStatus = "error";
      testVoiceError = err instanceof Error ? err.message : "Failed to play voice";
    }
  }

  onMount(() => {
    if (selectedProvider) {
      fetchVoicesForProvider(selectedProvider);
    }
  });

  // Determine current voice selection for the voice dropdown
  const currentVoiceId = $derived(
    selectedProvider === "elevenlabs"
      ? (providerState.elevenlabs?.voice_id ?? "")
      : (providerState[selectedProvider]?.voice ?? ""),
  );

  // Model options per provider
  const OPENAI_MODELS = ["gpt-4o-mini-tts", "tts-1", "tts-1-hd"];
  const GEMINI_MODELS = ["gemini-2.5-flash-preview-tts", "gemini-2.5-pro-preview-tts"];

  const modelOptions = $derived(
    selectedProvider === "openai"
      ? OPENAI_MODELS
      : selectedProvider === "gemini"
        ? GEMINI_MODELS
        : selectedProvider === "elevenlabs"
          ? ["eleven_multilingual_v2"]
          : [],
  );

  const currentModel = $derived(currentConfig.model ?? currentProviderMeta?.default_model ?? "");
</script>

<div class="tts-tab">
  <div class="field">
    <label for="tts-provider-select">TTS Provider:</label>
    <select
      id="tts-provider-select"
      aria-label="TTS Provider"
      value={selectedProvider}
      onchange={handleProviderChange}
    >
      {#each ttsProviders as p (p.key)}
        <option value={p.key}>{p.label}</option>
      {/each}
    </select>
  </div>

  <div class="field checkbox-field">
    <label>
      <input
        type="checkbox"
        checked={autoGenerate}
        onchange={handleAutoGenerateToggle}
      />
      Auto-generate audio after story
    </label>
  </div>

  {#if selectedProvider}
    <div class="field">
      <label for="tts-api-key">{currentProviderMeta?.api_key_label ?? "API Key:"}</label>
      <input
        id="tts-api-key"
        type="password"
        aria-label="API Key"
        value={currentConfig.api_key ?? ""}
        oninput={handleApiKeyInput}
        onblur={handleApiKeyBlur}
      />
    </div>

    {#if currentProviderMeta?.api_key_url || currentProviderMeta?.pricing_url}
      <div class="links">
        {#if currentProviderMeta.api_key_url}
          <a href={currentProviderMeta.api_key_url} target="_blank" rel="noreferrer">Get API key</a>
        {/if}
        {#if currentProviderMeta.api_key_url && currentProviderMeta.pricing_url} | {/if}
        {#if currentProviderMeta.pricing_url}
          <a href={currentProviderMeta.pricing_url} target="_blank" rel="noreferrer">Pricing</a>
        {/if}
      </div>
    {/if}

    <div class="field">
      <label for="tts-model">Model:</label>
      {#if selectedProvider === "elevenlabs"}
        <input
          id="tts-model"
          type="text"
          value={currentModel}
          disabled
        />
      {:else}
        <input
          id="tts-model"
          type="text"
          list="tts-model-list"
          value={currentModel}
          oninput={handleModelChange}
        />
        <datalist id="tts-model-list">
          {#each modelOptions as m (m)}
            <option value={m}>{m}</option>
          {/each}
        </datalist>
      {/if}
    </div>

    <div class="field">
      <label for="tts-voice">Voice:</label>
      <select
        id="tts-voice"
        value={currentVoiceId}
        onchange={handleVoiceChange}
      >
        {#if voices.length === 0 && fetchVoicesStatus !== "pending"}
          <option value="">— no voices loaded —</option>
        {/if}
        {#each voices as v (v.id)}
          <option value={v.id}>{v.name}</option>
        {/each}
      </select>
      <span class="voice-status">
        {#if fetchVoicesStatus === "pending"}
          <span class="loading">Loading voices…</span>
        {:else if fetchVoicesStatus === "error"}
          <span class="error">{fetchVoicesError}</span>
        {/if}
      </span>
    </div>

    <div class="test-row">
      <button
        onclick={handleTestVoice}
        disabled={testVoiceStatus === "pending"}
      >
        Test Voice
      </button>
      <AsyncStatus
        status={testVoiceStatus}
        message={testVoiceMessage}
        error={testVoiceError}
        result={testVoiceMessage}
      />
    </div>
  {/if}
</div>

<style>
  .tts-tab {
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

  .field select,
  .field input {
    padding: 6px 8px;
    border: 1px solid #ccc;
    border-radius: 4px;
    font-size: 13px;
  }

  .field select:focus,
  .field input:focus {
    outline: none;
    border-color: #0066cc;
    box-shadow: 0 0 0 2px rgba(0, 102, 204, 0.2);
  }

  .voice-status {
    font-size: 12px;
    margin-top: 2px;
  }

  .loading {
    color: #666;
  }

  .error {
    color: #dc3545;
  }

  .test-row {
    display: flex;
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
