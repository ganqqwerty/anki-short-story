// ---------------------------------------------------------------------------
// Card data
// ---------------------------------------------------------------------------

export interface Card {
  card_id: number;
  word: string;
  definition: string;
  sentence: string;
  again_count: number;
}

export interface Tweak {
  label: string;
  prompt: string;
}

// ---------------------------------------------------------------------------
// Hobo mode
// ---------------------------------------------------------------------------

export interface ProviderURL {
  name: string;
  url: string;
  supports_prefill: boolean;
  prefilled_url: string | null;
}

export interface HoboState {
  active: boolean;
  reason: string;
  prompt: string;
  provider_urls: ProviderURL[];
  prompt_too_long: boolean;
  prompt_length: number;
  video_url: string;
}

// ---------------------------------------------------------------------------
// Config subset (story-relevant fields only)
// ---------------------------------------------------------------------------

export interface CardSelectionConfig {
  strategy: string;
  days_back: number;
  suspended: string;
  limit: number;
  randomize_order: boolean;
}

export interface StoryConfig {
  card_view_mode: "compact" | "detailed";
  clickable_words: boolean;
  tts_configured: boolean;
  tts_auto_generate: boolean;
  card_selection: CardSelectionConfig;
}

// ---------------------------------------------------------------------------
// Initial state (injected by Python as window.__INITIAL_STATE__)
// ---------------------------------------------------------------------------

export interface StoryInitialState {
  cards: Card[];
  tweaks: Tweak[];
  config: StoryConfig;
  hobo_mode: HoboState;
  fsrs_enabled: boolean;
  unmapped_note_types: string[];
  is_dark_mode: boolean;
  version: string;
}

// ---------------------------------------------------------------------------
// Conversation / LLM messages
// ---------------------------------------------------------------------------

export interface Message {
  role: string;
  content: string;
}

// ---------------------------------------------------------------------------
// Async payloads (Python → JS callbacks)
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

// ---------------------------------------------------------------------------
// Async operation result types
// ---------------------------------------------------------------------------

export interface StoryGenerateResult {
  story: string;
  conversation: Message[];
  truncated: boolean;
}

export interface CardsRefreshResult {
  cards: Card[];
}

export interface TtsReadyResult {
  audio_base64: string;
  mime_type: string;
  file_path: string;
}

export interface HoboPromptResult {
  prompt: string;
  provider_urls: ProviderURL[];
  prompt_too_long: boolean;
  prompt_length: number;
}
