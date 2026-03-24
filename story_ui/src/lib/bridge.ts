/**
 * Bridge — the ONLY module that calls pycmd() and registers window.on* callbacks.
 *
 * All communication between the Svelte story UI and Python must go through this module.
 * ESLint rules TS-A and TS-B enforce this:
 *   TS-A: no pycmd() calls outside this file
 *   TS-B: no window.on* assignments outside this file
 */

import type {
  AsyncDonePayload,
  AsyncProgressPayload,
  StoryInitialState,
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
// Async operation
// ---------------------------------------------------------------------------

/** Start an async operation on the Python side. */
export function sendAsyncCmd(id: string, op: string, payload: unknown): void {
  sendBridgeCommand(`async_cmd:${JSON.stringify({ id, op, payload })}`);
}

// ---------------------------------------------------------------------------
// Simple (synchronous) commands
// ---------------------------------------------------------------------------

/** Open the Anki card browser filtered to a specific card. */
export function openBrowser(cardId: number): void {
  sendBridgeCommand(`open_browser:${cardId}`);
}

/** Open the add-on settings dialog. */
export function openSettings(): void {
  sendBridgeCommand("open_settings");
}

/** Toggle card view mode (compact ↔ detailed). */
export function toggleViewMode(): void {
  sendBridgeCommand("toggle_view_mode");
}

/** Open the save-file dialog for a TTS audio file. */
export function ttsDownload(filePath: string): void {
  sendBridgeCommand(`tts_download:${filePath}`);
}

// ---------------------------------------------------------------------------
// Callbacks registration — Python calls these via webview.eval()
// ---------------------------------------------------------------------------

export interface StoryBridgeCallbacks {
  onAsyncProgress?: (payload: AsyncProgressPayload) => void;
  onAsyncDone?: (payload: AsyncDonePayload) => void;
}

/**
 * Register all Python→JS callbacks.
 * Must be called once during App initialization.
 * All window.on* assignments are centralized here.
 */
export function registerCallbacks(callbacks: StoryBridgeCallbacks): void {
  if (callbacks.onAsyncProgress) {
    window.onAsyncProgress = callbacks.onAsyncProgress;
  }
  if (callbacks.onAsyncDone) {
    window.onAsyncDone = callbacks.onAsyncDone;
  }
}

// ---------------------------------------------------------------------------
// Global type augmentation
// ---------------------------------------------------------------------------

declare global {
  interface Window {
    __INITIAL_STATE__?: StoryInitialState;
    onAsyncProgress?: (payload: AsyncProgressPayload) => void;
    onAsyncDone?: (payload: AsyncDonePayload) => void;
  }
}
