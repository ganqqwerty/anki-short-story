/**
 * Tests for src/tabs/ai-tab.svelte
 *
 * Written BEFORE implementation (test-first).
 * Covers: provider options, API key field type, model auto-swap, test API flow.
 */

import { afterEach, describe, expect, it, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/svelte";
import { tick } from "svelte";
import {
  handleAsyncDone,
  _clearPendingForTest,
} from "../../src/lib/async-jobs.js";
import type { LlmConfig, ProviderMetadata } from "../../src/lib/types.js";
import AiTab from "../../src/tabs/ai-tab.svelte";

const pycmd = (globalThis as unknown as Record<string, ReturnType<typeof vi.fn>>)["pycmd"]!;

const PROVIDERS: ProviderMetadata[] = [
  {
    key: "openai",
    label: "OpenAI",
    api_key_label: "OpenAI API Key:",
    default_model: "gpt-4o-mini",
    api_key_url: "https://example.com",
    pricing_url: "https://example.com",
  },
  {
    key: "gemini",
    label: "Gemini",
    api_key_label: "Gemini API Key:",
    default_model: "gemini-2.0-flash",
    api_key_url: "https://example.com",
    pricing_url: "https://example.com",
  },
  {
    key: "anthropic",
    label: "Anthropic",
    api_key_label: "Anthropic API Key:",
    default_model: "claude-sonnet-4-5-20250929",
    api_key_url: "https://example.com",
    pricing_url: "https://example.com",
  },
];

const DEFAULT_LLM: LlmConfig = {
  provider: "openai",
  api_key: "sk-test",
  model: "gpt-4o-mini",
  prompt_template: "",
  prompt_card_fields: ["word", "sentence"],
  max_tokens: 1000,
  max_prompt_tokens: 20000,
};

afterEach(() => {
  _clearPendingForTest();
});

describe("AiTab", () => {
  it("changes the model without clearing the key", async () => {
    const onchange = vi.fn();
    const providers = PROVIDERS.map(p => ({ ...p, models: [p.default_model, "custom"] }));
    render(AiTab, { llm: DEFAULT_LLM, providers, onchange });
    await fireEvent.click(screen.getByRole("button", { name: "custom" }));
    expect(onchange).toHaveBeenCalledWith({ ...DEFAULT_LLM, model: "custom" });
  });

  it("all provider labels appear as <option> elements", () => {
    render(AiTab, {
      llm: DEFAULT_LLM,
      providers: PROVIDERS,
      onchange: vi.fn(),
    });
    for (const p of PROVIDERS) {
      expect(screen.getByRole("option", { name: p.label })).toBeInTheDocument();
    }
  });

  it("API key input has type=password", () => {
    render(AiTab, {
      llm: DEFAULT_LLM,
      providers: PROVIDERS,
      onchange: vi.fn(),
    });
    const input = screen.getByLabelText(/API Key/i);
    expect(input.getAttribute("type")).toBe("password");
  });

  it("switching providers selects the new default and clears the previous key", async () => {
    const onchange = vi.fn();
    render(AiTab, {
      llm: { ...DEFAULT_LLM, model: "my-custom-model" },
      providers: PROVIDERS,
      onchange,
    });
    const select = screen.getByRole("combobox", { name: "Provider:" });
    await fireEvent.change(select, { target: { value: "gemini" } });
    expect(onchange).toHaveBeenCalledWith(
      expect.objectContaining({ model: "gemini-2.0-flash", api_key: "" }),
    );
  });

  it("allows a custom model for the selected provider", async () => {
    const onchange = vi.fn();
    render(AiTab, {
      llm: DEFAULT_LLM,
      providers: PROVIDERS,
      onchange,
    });
    await fireEvent.input(screen.getByLabelText("Model:"), { target: { value: "my-custom-model" } });
    expect(onchange).toHaveBeenCalledWith({ ...DEFAULT_LLM, model: "my-custom-model" });
  });

  it("Test API button fires async_cmd with op=test_api", async () => {
    render(AiTab, {
      llm: DEFAULT_LLM,
      providers: PROVIDERS,
      onchange: vi.fn(),
    });
    const btn = screen.getByRole("button", { name: /test api/i });
    await fireEvent.click(btn);

    const call = pycmd.mock.calls.find((c) =>
      (c[0] as string).startsWith("async_cmd:"),
    );
    expect(call).toBeDefined();
    const parsed = JSON.parse(
      (call![0] as string).slice("async_cmd:".length),
    ) as { id: string; op: string; payload: { provider: string } };
    expect(parsed.op).toBe("test_api");
    expect(parsed.payload.provider).toBe("openai");
  });

  it("shows pending: button is disabled after clicking Test API", async () => {
    render(AiTab, {
      llm: DEFAULT_LLM,
      providers: PROVIDERS,
      onchange: vi.fn(),
    });
    const btn = screen.getByRole("button", { name: /test api/i });
    await fireEvent.click(btn);
    expect(btn).toBeDisabled();
  });

  it("shows success result after async done with ok=true", async () => {
    render(AiTab, {
      llm: DEFAULT_LLM,
      providers: PROVIDERS,
      onchange: vi.fn(),
    });
    const btn = screen.getByRole("button", { name: /test api/i });
    await fireEvent.click(btn);

    const call = pycmd.mock.calls.find((c) =>
      (c[0] as string).startsWith("async_cmd:"),
    );
    const { id } = JSON.parse(
      (call![0] as string).slice("async_cmd:".length),
    ) as { id: string };

    handleAsyncDone({ id, ok: true, result: { response: "Hello from GPT!" } });
    // Flush promise resolution microtasks, then Svelte's render tick
    await Promise.resolve();
    await tick();

    expect(screen.getByText(/Hello from GPT!/)).toBeInTheDocument();
  });

  it("shows error text after async done with ok=false", async () => {
    render(AiTab, {
      llm: DEFAULT_LLM,
      providers: PROVIDERS,
      onchange: vi.fn(),
    });
    const btn = screen.getByRole("button", { name: /test api/i });
    await fireEvent.click(btn);

    const call = pycmd.mock.calls.find((c) =>
      (c[0] as string).startsWith("async_cmd:"),
    );
    const { id } = JSON.parse(
      (call![0] as string).slice("async_cmd:".length),
    ) as { id: string };

    handleAsyncDone({ id, ok: false, error: "API key invalid" });
    // Flush promise resolution microtasks, then Svelte's render tick
    await Promise.resolve();
    await tick();

    expect(screen.getByText(/API key invalid/)).toBeInTheDocument();
  });

  it("propagates provider change via onchange", async () => {
    const onchange = vi.fn();
    render(AiTab, {
      llm: DEFAULT_LLM,
      providers: PROVIDERS,
      onchange,
    });
    const select = screen.getByRole("combobox", { name: "Provider:" });
    await fireEvent.change(select, { target: { value: "anthropic" } });
    expect(onchange).toHaveBeenCalledWith(
      expect.objectContaining({ provider: "anthropic" }),
    );
  });

  it("propagates max completion tokens via onchange", async () => {
    const onchange = vi.fn();
    render(AiTab, {
      llm: DEFAULT_LLM,
      providers: PROVIDERS,
      onchange,
    });
    const input = screen.getByLabelText(/max completion tokens/i);
    await fireEvent.input(input, { target: { value: "3500" } });
    expect(onchange).toHaveBeenCalledWith(
      expect.objectContaining({ max_tokens: 3500 }),
    );
  });
});
