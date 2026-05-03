import {
  invalidate,
  loadAudio,
  onEnded,
  pause,
  play,
  setFilePath,
  stop,
  ttsState,
} from "$lib/tts-player.svelte.js";

class MockAudio {
  src: string;
  currentTime = 0;
  pause = vi.fn();
  play = vi.fn(() => Promise.resolve());
  private listeners = new Map<string, Set<() => void>>();

  constructor(src: string) {
    this.src = src;
  }

  addEventListener(event: string, callback: () => void): void {
    const callbacks = this.listeners.get(event) ?? new Set<() => void>();
    callbacks.add(callback);
    this.listeners.set(event, callbacks);
  }

  removeEventListener(event: string, callback: () => void): void {
    this.listeners.get(event)?.delete(callback);
  }

  emit(event: string): void {
    for (const callback of this.listeners.get(event) ?? []) {
      callback();
    }
  }
}

describe("tts-player", () => {
  let audioInstances: MockAudio[];

  beforeEach(() => {
    audioInstances = [];
    vi.stubGlobal("Audio", vi.fn((src: string) => {
      const audio = new MockAudio(src);
      audioInstances.push(audio);
      return audio;
    }));
    onEnded(() => {});
    invalidate();
  });

  afterEach(() => {
    invalidate();
    vi.unstubAllGlobals();
  });

  it("loads audio and resets playback state", () => {
    loadAudio("Zm9v", "audio/mp3");

    expect(audioInstances).toHaveLength(1);
    expect(audioInstances[0]?.src).toBe("data:audio/mp3;base64,Zm9v");
    expect(ttsState.hasAudio).toBe(true);
    expect(ttsState.isPlaying).toBe(false);
  });

  it("plays and pauses the current audio", () => {
    loadAudio("Zm9v", "audio/mp3");

    play();
    expect(ttsState.isPlaying).toBe(true);

    pause();
    expect(audioInstances[0]?.pause).toHaveBeenCalled();
    expect(ttsState.isPlaying).toBe(false);
  });

  it("resets state when play rejects", async () => {
    loadAudio("Zm9v", "audio/mp3");
    audioInstances[0]!.play.mockReturnValue(Promise.reject(new Error("blocked")));

    play();
    await Promise.resolve();

    expect(ttsState.isPlaying).toBe(false);
  });

  it("stops playback and rewinds current time", () => {
    loadAudio("Zm9v", "audio/mp3");
    audioInstances[0]!.currentTime = 12;

    stop();

    expect(audioInstances[0]?.pause).toHaveBeenCalled();
    expect(audioInstances[0]?.currentTime).toBe(0);
    expect(ttsState.isPlaying).toBe(false);
  });

  it("invalidates audio and clears file state", () => {
    loadAudio("Zm9v", "audio/mp3");
    setFilePath("/tmp/audio.mp3");

    invalidate();

    expect(ttsState.hasAudio).toBe(false);
    expect(ttsState.isPlaying).toBe(false);
    expect(ttsState.filePath).toBe("");
  });

  it("fires the ended callback and clears playing state", () => {
    const ended = vi.fn();
    onEnded(ended);
    loadAudio("Zm9v", "audio/mp3");

    play();
    audioInstances[0]?.emit("ended");

    expect(ttsState.isPlaying).toBe(false);
    expect(ended).toHaveBeenCalledTimes(1);
  });
});
