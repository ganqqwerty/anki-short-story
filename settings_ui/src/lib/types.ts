// ---------------------------------------------------------------------------
// Config — mirrors config.json exactly
// ---------------------------------------------------------------------------

export interface CardSelection {
  limit: number;
  days_back: number;
  strategy: string;
  suspended: string;
  randomize_order: boolean;
}

export interface LlmConfig {
  provider: string;
  api_key: string;
  model: string;
  prompt_template: string;
  prompt_card_fields: PromptCardField[];
  max_tokens: number;
  max_prompt_tokens: number;
}

export type PromptCardField = "word" | "definition" | "sentence" | "again_count";

export interface TtsProviderConfig {
  api_key: string;
  voice?: string;
  model?: string;
  voice_id?: string;
  voice_name?: string;
}

export interface TtsConfig {
  provider: string;
  auto_generate: boolean;
  openai: TtsProviderConfig;
  elevenlabs: TtsProviderConfig;
  gemini: TtsProviderConfig;
}

export interface PromptVariable {
  name: string;
  values: string[];
  use_in_prompt: boolean;
}

export interface Tweak {
  label: string;
  prompt: string;
}

export interface FieldMapping {
  target_word: string;
  definition: string;
  target_sentence: string;
}

export interface AutoMapFieldResult {
  model_id: number;
  model_name: string;
  mapping: FieldMapping | null;
  not_language: boolean;
  error: string | null;
}

export interface Config {
  _config_version: number;
  mappings: Record<string, FieldMapping>;
  card_selection: CardSelection;
  llm: LlmConfig;
  tts: TtsConfig;
  prompt_variables: PromptVariable[];
  show_story_on_congrats: boolean;
  always_show_hobo_mode: boolean;
  /** @deprecated Removed in Stage 2 — annotated_mode replaces this. Kept for backward compat. */
  clickable_words_in_story?: boolean;
  card_view_mode: "compact" | "detailed";
  debug_logging: boolean;
  tweaks: Tweak[];
  annotated_mode?: boolean;
  target_language?: string;
  translation_language?: string;
  tooltip_trigger?: "click" | "modifier_hover";
}

// ---------------------------------------------------------------------------
// Initial state — provided by Python before the app mounts
// ---------------------------------------------------------------------------

export interface NoteType {
  id: number;
  name: string;
  fields: string[];
}

export interface ProviderMetadata {
  key: string;
  label: string;
  api_key_label: string;
  default_model: string;
  api_key_url: string;
  pricing_url: string;
  supports_structured_output?: boolean;
}

export interface TtsProviderMetadata {
  key: string;
  label: string;
  api_key_label: string;
  default_model: string;
  api_key_url: string;
  pricing_url: string;
}

export interface InitialState {
  config: Config;
  note_types: NoteType[];
  providers: ProviderMetadata[];
  tts_providers: TtsProviderMetadata[];
  addon_dir: string;
  log_file_path: string;
  version: string;
}

// ---------------------------------------------------------------------------
// Async jobs
// ---------------------------------------------------------------------------

export type AsyncJobStatus = "idle" | "pending" | "done" | "error";

export interface AsyncJob {
  id: string;
  op: string;
  status: AsyncJobStatus;
  progress: number;
  message: string;
  result: unknown;
  error: string | null;
}

// ---------------------------------------------------------------------------
// Bridge callback payloads
// ---------------------------------------------------------------------------

export interface AsyncProgressPayload {
  id: string;
  progress: number;
  message: string;
}

export interface AsyncDonePayload {
  id: string;
  ok: boolean;
  result?: unknown;
  error?: string;
}

export interface ValidationResultPayload {
  valid: boolean;
  message?: string | null;
  warnings?: string[];
}

export interface PreviewResultPayload {
  prompt_text?: string | null;
  variable_choices?: Record<string, string>;
  error?: string | null;
}

export interface DefaultsLoadedPayload {
  template: string;
  variables: PromptVariable[];
  card_fields: PromptCardField[];
}

export interface SaveErrorPayload {
  error: string;
}

// ---------------------------------------------------------------------------
// Voice option (from fetch_voices)
// ---------------------------------------------------------------------------

export interface VoiceOption {
  id: string;
  name: string;
}
