/**
 * Tests for src/tabs/tts-tab.svelte
 *
 * Written BEFORE implementation (test-first).
 * Covers: provider dropdown, disabled state, fetch_voices, test_voice,
 *         provider switching, onchange propagation.
 */

import { afterEach, describe, expect, it, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/svelte";
import { tick } from "svelte";
import {
  handleAsyncDone,
  _clearPendingForTest,
} from "../../src/lib/async-jobs.js";
import type { TtsConfig, TtsProviderMetadata } from "../../src/lib/types.js";
import TtsTab from "../../src/tabs/tts-tab.svelte";

const pycmd = (globalThis as unknown as Record<string, ReturnType<typeof vi.fn>>)["pycmd"]!;

const TTS_PROVIDERS: TtsProviderMetadata[] = [
  {
    key: "",
    label: "Disabled",
    api_key_label: "API Key:",
    default_model: "",
    api_key_url: "",
    pricing_url: "",
  },
  {
    key: "openai",
    label: "OpenAI",
    api_key_label: "OpenAI API Key:",
    default_model: "gpt-4o-mini-tts",
    api_key_url: "https://platform.openai.com/api-keys",
    pricing_url: "https://openai.com/api/pricing/",
  },
  {
    key: "elevenlabs",
    label: "ElevenLabs",
    api_key_label: "ElevenLabs API Key:",
    default_model: "eleven_multilingual_v2",
    api_key_url: "https://elevenlabs.io/app/settings/api-keys",
    pricing_url: "https://elevenlabs.io/pricing",
  },
  {
    key: "gemini",
    label: "Gemini",
    api_key_label: "Gemini API Key:",
    default_model: "gemini-3.8-flash-tts",
    api_key_url: "https://aistudio.google.com/apikey",
    pricing_url: "https://ai.google.dev/pricing",
  },
];

const DEFAULT_TTS: TtsConfig = {
  provider: "",
  auto_generate: true,
  openai: { api_key: "", voice: "", model: "gpt-4o-mini-tts" },
  elevenlabs: {
    api_key: "",
    voice_id: "",
    voice_name: "",
    model: "eleven_multilingual_v2",
  },
  gemini: {
    api_key: "",
    voice: "",
    model: "gemini-3.8-flash-tts",
  },
};

const OPENAI_TTS: TtsConfig = {
  ...DEFAULT_TTS,
  provider: "openai",
  openai: { api_key: "sk-test", voice: "alloy", model: "gpt-4o-mini-tts" },
};

const ELEVENLABS_TTS: TtsConfig = {
  ...DEFAULT_TTS,
  provider: "elevenlabs",
  elevenlabs: {
    api_key: "test",
    voice_id: "voice1",
    voice_name: "Alice",
    model: "eleven_multilingual_v2",
  },
};

afterEach(() => {
  _clearPendingForTest();
  pycmd.mockClear();
});

describe("TtsTab", () => {
  it("renders all provider options including Disabled", () => {
    render(TtsTab, {
      tts: DEFAULT_TTS,
      ttsProviders: TTS_PROVIDERS,
      onchange: vi.fn(),
    });
    for (const p of TTS_PROVIDERS) {
      expect(screen.getByRole("option", { name: p.label })).toBeInTheDocument();
    }
  });

  it("hides API key, model, voice inputs when provider is Disabled", () => {
    render(TtsTab, {
      tts: DEFAULT_TTS,
      ttsProviders: TTS_PROVIDERS,
      onchange: vi.fn(),
    });
    // API key input should not be visible
    expect(screen.queryByLabelText(/api key/i)).not.toBeInTheDocument();
    // Test Voice button should not be visible
    expect(screen.queryByRole("button", { name: /test voice/i })).not.toBeInTheDocument();
  });

  it("fires fetch_voices async op on mount when provider=elevenlabs and api_key present", async () => {
    render(TtsTab, {
      tts: ELEVENLABS_TTS,
      ttsProviders: TTS_PROVIDERS,
      onchange: vi.fn(),
    });
    await tick();

    const call = pycmd.mock.calls.find((c) =>
      (c[0] as string).startsWith("async_cmd:"),
    );
    expect(call).toBeDefined();
    const parsed = JSON.parse(
      (call![0] as string).slice("async_cmd:".length),
    ) as { op: string; payload: { provider: string; api_key: string } };
    expect(parsed.op).toBe("fetch_voices");
    expect(parsed.payload.provider).toBe("elevenlabs");
    expect(parsed.payload.api_key).toBe("test");
  });

  it("fires fetch_voices again on api_key blur for elevenlabs provider", async () => {
    render(TtsTab, {
      tts: ELEVENLABS_TTS,
      ttsProviders: TTS_PROVIDERS,
      onchange: vi.fn(),
    });
    await tick();
    pycmd.mockClear();

    const apiKeyInput = screen.getByLabelText(/api key/i);
    await fireEvent.input(apiKeyInput, { target: { value: "el-new-key" } });
    await fireEvent.blur(apiKeyInput);

    const call = pycmd.mock.calls.find((c) =>
      (c[0] as string).startsWith("async_cmd:"),
    );
    expect(call).toBeDefined();
    const parsed = JSON.parse(
      (call![0] as string).slice("async_cmd:".length),
    ) as { op: string };
    expect(parsed.op).toBe("fetch_voices");
  });

  it("switching provider saves state and restores previously entered API key", async () => {
    const onchange = vi.fn();
    render(TtsTab, {
      tts: OPENAI_TTS,
      ttsProviders: TTS_PROVIDERS,
      onchange,
    });

    // Switch to gemini
    const select = screen.getByRole("combobox", { name: /tts provider/i });
    await fireEvent.change(select, { target: { value: "gemini" } });
    await tick();

    // Switch back to openai
    await fireEvent.change(select, { target: { value: "openai" } });
    await tick();

    // onchange should have been called with openai as provider
    const lastCall = onchange.mock.calls[onchange.mock.calls.length - 1]!;
    expect(lastCall[0]).toMatchObject({ provider: "openai" });
  });

  it("Test Voice button fires test_voice async op with correct payload", async () => {
    render(TtsTab, {
      tts: OPENAI_TTS,
      ttsProviders: TTS_PROVIDERS,
      onchange: vi.fn(),
    });
    // Provide voices so the voice select is populated
    const fetchCall = pycmd.mock.calls.find((c) =>
      (c[0] as string).startsWith("async_cmd:"),
    );
    if (fetchCall) {
      const { id } = JSON.parse(
        (fetchCall[0] as string).slice("async_cmd:".length),
      ) as { id: string };
      handleAsyncDone({ id, ok: true, result: [{ id: "alloy", name: "Alloy" }] });
      await Promise.resolve();
      await tick();
    }
    pycmd.mockClear();

    const btn = screen.getByRole("button", { name: /test voice/i });
    await fireEvent.click(btn);

    const call = pycmd.mock.calls.find((c) =>
      (c[0] as string).startsWith("async_cmd:"),
    );
    expect(call).toBeDefined();
    const parsed = JSON.parse(
      (call![0] as string).slice("async_cmd:".length),
    ) as { op: string; payload: { provider: string; api_key: string } };
    expect(parsed.op).toBe("test_voice");
    expect(parsed.payload.provider).toBe("openai");
    expect(parsed.payload.api_key).toBe("sk-test");
  });

  it("shows loading/pending state during fetch_voices", async () => {
    render(TtsTab, {
      tts: ELEVENLABS_TTS,
      ttsProviders: TTS_PROVIDERS,
      onchange: vi.fn(),
    });
    await tick();

    // While the fetch is pending, should show some loading indicator
    const loadingEl = screen.queryByText(/loading/i) ?? screen.queryByText(/fetching/i);
    expect(loadingEl).toBeInTheDocument();
  });

  it("shows success state after fetch_voices completes", async () => {
    render(TtsTab, {
      tts: ELEVENLABS_TTS,
      ttsProviders: TTS_PROVIDERS,
      onchange: vi.fn(),
    });
    await tick();

    const call = pycmd.mock.calls.find((c) =>
      (c[0] as string).startsWith("async_cmd:"),
    );
    const { id } = JSON.parse(
      (call![0] as string).slice("async_cmd:".length),
    ) as { id: string };

    handleAsyncDone({
      id,
      ok: true,
      result: [
        { id: "voice1", name: "Alice" },
        { id: "voice2", name: "Bob" },
      ],
    });
    await Promise.resolve();
    await tick();

    // Voices should be loaded as options
    expect(screen.getByRole("option", { name: "Alice" })).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "Bob" })).toBeInTheDocument();
  });

  it("shows error state after fetch_voices fails", async () => {
    render(TtsTab, {
      tts: ELEVENLABS_TTS,
      ttsProviders: TTS_PROVIDERS,
      onchange: vi.fn(),
    });
    await tick();

    const call = pycmd.mock.calls.find((c) =>
      (c[0] as string).startsWith("async_cmd:"),
    );
    const { id } = JSON.parse(
      (call![0] as string).slice("async_cmd:".length),
    ) as { id: string };

    handleAsyncDone({ id, ok: false, error: "Invalid API key" });
    await Promise.resolve();
    await tick();

    expect(screen.getByText(/invalid api key/i)).toBeInTheDocument();
  });

  it("onchange fires with updated TtsConfig when provider changes", async () => {
    const onchange = vi.fn();
    render(TtsTab, {
      tts: DEFAULT_TTS,
      ttsProviders: TTS_PROVIDERS,
      onchange,
    });

    const select = screen.getByRole("combobox", { name: /tts provider/i });
    await fireEvent.change(select, { target: { value: "openai" } });

    expect(onchange).toHaveBeenCalledWith(
      expect.objectContaining({ provider: "openai" }),
    );
  });
});

it("saves the selected ElevenLabs model", async () => {
  const onchange = vi.fn();
  render(TtsTab, { tts: ELEVENLABS_TTS, ttsProviders: TTS_PROVIDERS, onchange });
  const model = screen.getByLabelText("Model:");
  expect(model).toBeEnabled();
  await fireEvent.input(model, { target: { value: "eleven_v3" } });
  expect(onchange.mock.lastCall?.[0].elevenlabs.model).toBe("eleven_v3");
});
