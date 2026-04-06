<script lang="ts">
  import { onMount } from "svelte";
  import {
    handleAsyncDone,
    handleAsyncProgress,
  } from "$lib/async-jobs.js";
  import {
    registerCallbacks,
    settingsCancel,
    settingsResetDefaults,
    settingsSave,
  } from "$lib/bridge.js";
  import { logger } from "$lib/logger.js";
  import type {
    Config,
    DefaultsLoadedPayload,
    InitialState,
    PromptCardField,
    PromptVariable,
    PreviewResultPayload,
    ValidationResultPayload,
  } from "$lib/types.js";
  import AiTab from "./tabs/ai-tab.svelte";
  import AnnotatedTab from "./tabs/annotated-tab.svelte";
  import FieldsTab from "./tabs/fields-tab.svelte";
  import PromptTab from "./tabs/prompt-tab.svelte";
  import TtsTab from "./tabs/tts-tab.svelte";
  import ParamsTab from "./tabs/params-tab.svelte";
  import TweaksTab from "./tabs/tweaks-tab.svelte";

  // ---------------------------------------------------------------------------
  // Initial state from Python
  // ---------------------------------------------------------------------------
  const initialState: InitialState = window.__INITIAL_STATE__ ?? {
    config: {} as Config,
    note_types: [],
    providers: [],
    tts_providers: [],
    addon_dir: "",
    log_file_path: "",
    version: "",
  };

  // Working copy of config — mutated by tab components
  let config = $state<Config>(structuredClone(initialState.config));

  // Prompt tab state (driven by Python callbacks)
  let validationResult = $state<ValidationResultPayload | null>(null);
  let previewResult = $state<PreviewResultPayload | null>(null);

  // ---------------------------------------------------------------------------
  // Tab navigation
  // ---------------------------------------------------------------------------
  const TABS = [
    { id: "ai", label: "AI services" },
    { id: "prompt", label: "Prompt" },
    { id: "fields", label: "Fields for the stories" },
    { id: "tts", label: "Text-to-Speech" },
    { id: "params", label: "Story generation params" },
    { id: "tweaks", label: "Tweak buttons" },
    { id: "annotated", label: "Annotated mode" },
  ] as const;

  type TabId = (typeof TABS)[number]["id"];
  let activeTab = $state<TabId>("ai");

  // ---------------------------------------------------------------------------
  // Bridge callbacks
  // ---------------------------------------------------------------------------
  onMount(() => {
    logger.info("settings UI mounted", { version: initialState.version });

    registerCallbacks({
      onAsyncProgress: handleAsyncProgress,
      onAsyncDone: handleAsyncDone,
      onSaveError: (payload) => {
        logger.error("save error from Python", payload);
      },
      onValidationResult: (payload) => {
        validationResult = payload;
      },
      onPreviewResult: (payload) => {
        previewResult = payload;
      },
      onDefaultsLoaded: (payload: DefaultsLoadedPayload) => {
        config.llm.prompt_template = payload.template;
        config.llm.prompt_card_fields = payload.card_fields;
        config.prompt_variables = payload.variables;
      },
    });
  });

  // ---------------------------------------------------------------------------
  // OK / Cancel / Reset
  // ---------------------------------------------------------------------------
  function handleOk(): void {
    logger.info("OK clicked — saving config");
    settingsSave(config);
  }

  function handleCancel(): void {
    settingsCancel();
  }

  function handleReset(): void {
    settingsResetDefaults();
  }
</script>

<div class="settings-root">
  <!-- Tab navigation -->
  <div class="tab-nav" role="tablist" aria-label="Settings sections">
    {#each TABS as tab (tab.id)}
      <button
        id={`tab-${tab.id}`}
        class="tab-btn"
        class:active={activeTab === tab.id}
        role="tab"
        type="button"
        aria-selected={activeTab === tab.id}
        aria-controls={`panel-${tab.id}`}
        onclick={() => (activeTab = tab.id)}
      >
        {tab.label}
      </button>
    {/each}
  </div>

  <!-- Tab content area -->
  <div
    class="tab-content"
    id={`panel-${activeTab}`}
    role="tabpanel"
    aria-labelledby={`tab-${activeTab}`}
  >
    {#if activeTab === "ai"}
      <AiTab
        llm={config.llm}
        providers={initialState.providers}
        onchange={(l) => { config.llm = l; }}
      />
    {:else if activeTab === "prompt"}
      <PromptTab
        template={config.llm.prompt_template}
        promptCardFields={config.llm.prompt_card_fields}
        annotatedMode={config.annotated_mode ?? false}
        targetLanguage={config.target_language ?? ""}
        translationLanguage={config.translation_language ?? ""}
        variables={config.prompt_variables}
        {validationResult}
        {previewResult}
        onTemplateChange={(t: string) => { config.llm.prompt_template = t; }}
        onLanguageChange={(state: { targetLanguage: string; translationLanguage: string }) => {
          config.target_language = state.targetLanguage;
          config.translation_language = state.translationLanguage;
        }}
        onPromptCardFieldsChange={(fields: PromptCardField[]) => { config.llm.prompt_card_fields = fields; }}
        onVariablesChange={(v: PromptVariable[]) => { config.prompt_variables = v; }}
      />
    {:else if activeTab === "fields"}
      <FieldsTab
        noteTypes={initialState.note_types}
        mappings={config.mappings}
        llm={config.llm}
        onchange={(m) => { config.mappings = m; }}
      />
    {:else if activeTab === "tts"}
      <TtsTab
        tts={config.tts}
        ttsProviders={initialState.tts_providers}
        onchange={(t) => { config.tts = t; }}
      />
    {:else if activeTab === "params"}
      <ParamsTab
        cardSelection={config.card_selection}
        showStoryOnCongrats={config.show_story_on_congrats}
        debugLogging={config.debug_logging}
        alwaysHoboMode={config.always_show_hobo_mode}
        cardViewMode={config.card_view_mode}
        logFilePath={initialState.log_file_path}
        addonDir={initialState.addon_dir}
        onchange={(p) => {
          config.card_selection = p.cardSelection;
          config.show_story_on_congrats = p.showStoryOnCongrats;
          config.debug_logging = p.debugLogging;
          config.always_show_hobo_mode = p.alwaysHoboMode;
          config.card_view_mode = p.cardViewMode;
        }}
      />
    {:else if activeTab === "tweaks"}
      <TweaksTab
        tweaks={config.tweaks}
        llm={config.llm}
        defaultTweaks={initialState.config.tweaks}
        onchange={(t) => { config.tweaks = t; }}
      />
    {:else if activeTab === "annotated"}
      <AnnotatedTab
        annotatedMode={config.annotated_mode ?? false}
        tooltipTrigger={config.tooltip_trigger ?? "click"}
        providerSupportsStructuredOutput={
          initialState.providers.find((p) => p.key === config.llm.provider)
            ?.supports_structured_output ?? false
        }
        onchange={(s) => {
          config.annotated_mode = s.annotatedMode;
          config.tooltip_trigger = s.tooltipTrigger;
        }}
      />
    {/if}
  </div>

  <!-- Footer buttons -->
  <footer class="footer-buttons">
    <button class="btn btn-secondary" type="button" onclick={handleReset}>
      Reset All Settings
    </button>
    <div class="spacer"></div>
    <span class="version">v{initialState.version}</span>
    <button class="btn btn-secondary" type="button" onclick={handleCancel}>Cancel</button>
    <button class="btn btn-primary" type="button" onclick={handleOk}>OK</button>
  </footer>
</div>

<style>
  .settings-root {
    display: flex;
    flex-direction: column;
    height: 100vh;
    font-family: system-ui, -apple-system, sans-serif;
  }

  .tab-nav {
    display: flex;
    border-bottom: 1px solid #ddd;
    padding: 0 8px;
    gap: 2px;
  }

  .tab-btn {
    padding: 8px 14px;
    border: none;
    background: transparent;
    cursor: pointer;
    border-bottom: 2px solid transparent;
    font-size: 13px;
  }

  .tab-btn:hover {
    background: #f0f0f0;
  }

  .tab-btn.active {
    border-bottom-color: #0066cc;
    font-weight: 600;
  }

  .tab-content {
    flex: 1;
    overflow-y: auto;
    padding: 16px;
  }

  .footer-buttons {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 8px 16px;
    border-top: 1px solid #ddd;
  }

  .spacer {
    flex: 1;
  }

  .version {
    font-size: 11px;
    color: #999;
  }

  .btn {
    padding: 6px 16px;
    border-radius: 4px;
    border: 1px solid #ccc;
    cursor: pointer;
    font-size: 13px;
  }

  .btn-primary {
    background: #0066cc;
    color: white;
    border-color: #0066cc;
  }

  .btn-primary:hover {
    background: #0052a3;
  }

  .btn-secondary {
    background: white;
  }

  .btn-secondary:hover {
    background: #f0f0f0;
  }
</style>
