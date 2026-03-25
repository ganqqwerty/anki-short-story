/**
 * TTS audio player — manages a single Audio element for story playback.
 *
 * State is tracked reactively via a $state object.
 * The Audio element is created programmatically (not in the DOM).
 */

let _audio: HTMLAudioElement | null = null;
let _onEndedCallback: (() => void) | null = null;

/** Reactive TTS state — mutate properties to trigger reactivity. */
export const ttsState = $state({
  hasAudio: false,
  isPlaying: false,
  filePath: "",
});

/**
 * Load audio from a base64-encoded string.
 */
export function loadAudio(base64: string, mimeType: string): void {
  stop();
  const dataUrl = `data:${mimeType};base64,${base64}`;
  _audio = new Audio(dataUrl);
  _audio.addEventListener("ended", _handleEnded);
  ttsState.hasAudio = true;
  ttsState.isPlaying = false;
}

/**
 * Set the file path for download.
 */
export function setFilePath(path: string): void {
  ttsState.filePath = path;
}

/**
 * Play the loaded audio.
 */
export function play(): void {
  if (!_audio) return;
  _audio.play().catch(() => {
    ttsState.isPlaying = false;
  });
  ttsState.isPlaying = true;
}

/**
 * Pause the audio.
 */
export function pause(): void {
  if (!_audio) return;
  _audio.pause();
  ttsState.isPlaying = false;
}

/**
 * Stop and reset playback position.
 */
export function stop(): void {
  if (_audio) {
    _audio.pause();
    _audio.currentTime = 0;
    _audio.removeEventListener("ended", _handleEnded);
  }
  ttsState.isPlaying = false;
}

/**
 * Discard the current audio entirely.
 */
export function invalidate(): void {
  stop();
  _audio = null;
  ttsState.hasAudio = false;
  ttsState.isPlaying = false;
  ttsState.filePath = "";
}

/**
 * Register a callback for when playback ends.
 */
export function onEnded(callback: () => void): void {
  _onEndedCallback = callback;
}

function _handleEnded(): void {
  ttsState.isPlaying = false;
  if (_onEndedCallback) _onEndedCallback();
}
