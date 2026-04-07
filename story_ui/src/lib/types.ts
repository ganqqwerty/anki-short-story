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
  debug_mode: boolean;
  tts_configured: boolean;
  tts_auto_generate: boolean;
  card_selection: CardSelectionConfig;
  annotated_mode?: boolean;
  target_language?: string;
  translation_language?: string;
  tooltip_trigger?: "click" | "modifier_hover";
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
// Annotated mode — structured story data
// ---------------------------------------------------------------------------

export interface AnnotatedToken {
  word: string;
  pos:
    | "NOUN"
    | "VERB"
    | "ADJ"
    | "ADV"
    | "DET"
    | "PRON"
    | "ADP"
    | "AUX"
    | "CCONJ"
    | "SCONJ"
    | "PART"
    | "INTJ"
    | "NUM"
    | "PUNCT"
    | "SYM"
    | "X";
  translation?: string;
  lemma?: string;
  ipa?: string;
  group?: number;
  card_id?: number;
  space_after?: boolean;
}

export interface AnnotatedGroup {
  id: number;
  phrase: string;
  translation: string;
}

export interface AnnotatedSentence {
  original: string;
  translation: string;
  tokens: AnnotatedToken[];
  groups: AnnotatedGroup[];
  /** Set by the backend when token-level rendering is still possible. */
  _interactive?: boolean;
  /** False when tokens no longer reproduce original exactly. */
  _reconstruction_ok?: boolean;
}

export interface AnnotatedParagraph {
  sentences: AnnotatedSentence[];
}

export interface AnnotatedStory {
  paragraphs: AnnotatedParagraph[];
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

/** Card metadata for tooltip card tab. Keyed by card_id. */
export interface CardMapEntry {
  word: string;
  definition: string;
  sentence: string;
}

export type CardMap = Record<number, CardMapEntry>;

export interface StoryGenerateResult {
  story: string;
  conversation: Message[];
  truncated: boolean;
  raw_llm_answer?: string;
  /** Present when annotated mode is active. */
  story_data?: AnnotatedStory;
  /** Reconstructed plain text for TTS/conversation (annotated mode). */
  story_text?: string;
  /** Whether this result was generated in annotated mode. */
  annotated?: boolean;
  /** Card metadata for tooltip card tab (annotated mode). */
  card_map?: CardMap;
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
