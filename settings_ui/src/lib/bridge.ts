/**
 * Bridge — the ONLY module that calls pycmd() and registers window.on* callbacks.
 *
 * All communication between the Svelte UI and Python must go through this module.
 * ESLint rules TS-A and TS-B enforce this:
 *   TS-A: no pycmd() calls outside this file
 *   TS-B: no window.on* assignments outside this file
 */

import type {
  AsyncDonePayload,
  AsyncProgressPayload,
  Config,
  DefaultsLoadedPayload,
  PromptCardField,
  PreviewResultPayload,
  SaveErrorPayload,
  ValidationResultPayload,
} from "./types.js";

// ---------------------------------------------------------------------------
// Low-level send — wraps pycmd()
// ---------------------------------------------------------------------------

/**
 * Send a raw command string to Python via pycmd.
 * pycmd is injected by Anki's AnkiWebView environment.
 */
export function sendBridgeCommand(command: string): void {
  if (typeof pycmd !== "undefined") {
    pycmd(command);
  }
}

// Declare the global pycmd function provided by Anki's webview
declare function pycmd(cmd: string): void;

// ---------------------------------------------------------------------------
// Settings lifecycle commands
// ---------------------------------------------------------------------------

/** Send the full config to Python and close the dialog (OK). */
export function settingsSave(config: Config): void {
  sendBridgeCommand(`settings_save:${JSON.stringify(config)}`);
}

/** Tell Python to reject the dialog (Cancel). */
export function settingsCancel(): void {
  sendBridgeCommand("settings_cancel");
}

/** Tell Python to show the reset confirmation and reject the dialog. */
export function settingsResetDefaults(): void {
  sendBridgeCommand("settings_reset_defaults");
}

// ---------------------------------------------------------------------------
// Async operation
// ---------------------------------------------------------------------------

/** Start an async operation on the Python side. */
export function sendAsyncCmd(id: string, op: string, payload: unknown): void {
  sendBridgeCommand(`async_cmd:${JSON.stringify({ id, op, payload })}`);
}

// ---------------------------------------------------------------------------
// Prompt tab commands (Phase 0 — carried over for Phase 1 migration)
// ---------------------------------------------------------------------------

/** Validate a prompt template. */
export function promptValidate(
  template: string,
  variables: unknown[],
  context: {
    annotatedMode: boolean;
    targetLanguage: string;
    translationLanguage: string;
    promptCardFields: PromptCardField[];
  },
): void {
  sendBridgeCommand(`prompt_validate:${JSON.stringify({
    template,
    variables,
    annotated_mode: context.annotatedMode,
    target_language: context.targetLanguage,
    translation_language: context.translationLanguage,
    prompt_card_fields: context.promptCardFields,
  })}`);
}

/** Request a prompt preview. */
export function promptPreview(
  template: string,
  variables: unknown[],
  context: {
    annotatedMode: boolean;
    targetLanguage: string;
    translationLanguage: string;
    promptCardFields: PromptCardField[];
  },
): void {
  sendBridgeCommand(`prompt_preview:${JSON.stringify({
    template,
    variables,
    annotated_mode: context.annotatedMode,
    target_language: context.targetLanguage,
    translation_language: context.translationLanguage,
    prompt_card_fields: context.promptCardFields,
  })}`);
}

/** Save prompt state (fire-and-forget during Phase 0 compatibility). */
export function promptSaveState(template: string, variables: unknown[]): void {
  sendBridgeCommand(`prompt_save_state:${JSON.stringify({ template, variables })}`);
}

/** Request default template and variables. */
export function promptResetDefaults(): void {
  sendBridgeCommand("prompt_reset_defaults");
}

// ---------------------------------------------------------------------------
// Callbacks registration — Python calls these via webview.eval()
// ---------------------------------------------------------------------------

export interface BridgeCallbacks {
  onAsyncProgress?: (payload: AsyncProgressPayload) => void;
  onAsyncDone?: (payload: AsyncDonePayload) => void;
  onValidationResult?: (payload: ValidationResultPayload) => void;
  onPreviewResult?: (payload: PreviewResultPayload) => void;
  onDefaultsLoaded?: (payload: DefaultsLoadedPayload) => void;
  onSaveError?: (payload: SaveErrorPayload) => void;
}

/**
 * Register all Python→JS callbacks.
 * Must be called once during App initialization.
 * All window.on* assignments are centralized here.
 */
export function registerCallbacks(callbacks: BridgeCallbacks): void {
  if (callbacks.onAsyncProgress) {
    window.onAsyncProgress = callbacks.onAsyncProgress;
  }
  if (callbacks.onAsyncDone) {
    window.onAsyncDone = callbacks.onAsyncDone;
  }
  if (callbacks.onValidationResult) {
    window.onValidationResult = callbacks.onValidationResult;
  }
  if (callbacks.onPreviewResult) {
    window.onPreviewResult = callbacks.onPreviewResult;
  }
  if (callbacks.onDefaultsLoaded) {
    window.onDefaultsLoaded = callbacks.onDefaultsLoaded;
  }
  if (callbacks.onSaveError) {
    window.onSaveError = callbacks.onSaveError;
  }
}

// ---------------------------------------------------------------------------
// Global type augmentation
// ---------------------------------------------------------------------------

declare global {
  interface Window {
    __INITIAL_STATE__?: import("./types.js").InitialState;
    onAsyncProgress?: (payload: AsyncProgressPayload) => void;
    onAsyncDone?: (payload: AsyncDonePayload) => void;
    onValidationResult?: (payload: ValidationResultPayload) => void;
    onPreviewResult?: (payload: PreviewResultPayload) => void;
    onDefaultsLoaded?: (payload: DefaultsLoadedPayload) => void;
    onSaveError?: (payload: SaveErrorPayload) => void;
  }
}
