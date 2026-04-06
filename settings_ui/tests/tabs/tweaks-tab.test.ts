/**
 * Tests for src/tabs/tweaks-tab.svelte
 *
 * Written BEFORE implementation (test-first).
 * Covers: renders tweaks, add/remove rows, restore defaults,
 *         suggest_tweak async op, onchange propagation.
 */

import { afterEach, describe, expect, it, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/svelte";
import { tick } from "svelte";
import {
  handleAsyncDone,
  _clearPendingForTest,
} from "../../src/lib/async-jobs.js";
import type { LlmConfig, Tweak } from "../../src/lib/types.js";
import TweaksTab from "../../src/tabs/tweaks-tab.svelte";

const pycmd = (globalThis as unknown as Record<string, ReturnType<typeof vi.fn>>)["pycmd"]!;

const DEFAULT_LLM: LlmConfig = {
  provider: "openai",
  api_key: "sk-test",
  model: "gpt-4o-mini",
  prompt_template: "",
  prompt_card_fields: ["word", "sentence"],
  max_tokens: 1000,
  max_prompt_tokens: 20000,
};

const INITIAL_TWEAKS: Tweak[] = [
  { label: "Shorter", prompt: "Make it shorter" },
  { label: "Longer", prompt: "Make it longer" },
];

const DEFAULT_TWEAKS: Tweak[] = [
  { label: "Shorter story", prompt: "Please make the story shorter while keeping all the target words." },
  { label: "Longer story", prompt: "Please make the story longer, adding more detail while keeping all the target words." },
];

afterEach(() => {
  _clearPendingForTest();
  pycmd.mockClear();
});

describe("TweaksTab", () => {
  it("renders initial tweaks list from props", () => {
    render(TweaksTab, {
      tweaks: INITIAL_TWEAKS,
      llm: DEFAULT_LLM,
      defaultTweaks: DEFAULT_TWEAKS,
      onchange: vi.fn(),
    });
    expect(screen.getByDisplayValue("Shorter")).toBeInTheDocument();
    expect(screen.getByDisplayValue("Longer")).toBeInTheDocument();
  });

  it("Add Tweak button appends a new empty row", async () => {
    render(TweaksTab, {
      tweaks: INITIAL_TWEAKS,
      llm: DEFAULT_LLM,
      defaultTweaks: DEFAULT_TWEAKS,
      onchange: vi.fn(),
    });
    const addBtn = screen.getByRole("button", { name: /add tweak/i });
    await fireEvent.click(addBtn);

    // Should now have 3 label inputs
    const labelInputs = screen.getAllByPlaceholderText(/button label/i);
    expect(labelInputs).toHaveLength(3);
  });

  it("Remove button removes that row", async () => {
    render(TweaksTab, {
      tweaks: INITIAL_TWEAKS,
      llm: DEFAULT_LLM,
      defaultTweaks: DEFAULT_TWEAKS,
      onchange: vi.fn(),
    });
    const removeBtns = screen.getAllByRole("button", { name: /remove/i });
    await fireEvent.click(removeBtns[0]!);

    // Only 1 label input should remain
    const labelInputs = screen.getAllByPlaceholderText(/button label/i);
    expect(labelInputs).toHaveLength(1);
    // The remaining one should be "Longer"
    expect(screen.getByDisplayValue("Longer")).toBeInTheDocument();
    expect(screen.queryByDisplayValue("Shorter")).not.toBeInTheDocument();
  });

  it("Restore Defaults replaces rows with default tweaks snapshot", async () => {
    const onchange = vi.fn();
    render(TweaksTab, {
      tweaks: INITIAL_TWEAKS,
      llm: DEFAULT_LLM,
      defaultTweaks: DEFAULT_TWEAKS,
      onchange,
    });
    const restoreBtn = screen.getByRole("button", { name: /restore defaults/i });
    await fireEvent.click(restoreBtn);

    expect(screen.getByDisplayValue("Shorter story")).toBeInTheDocument();
    expect(screen.getByDisplayValue("Longer story")).toBeInTheDocument();
    expect(screen.queryByDisplayValue("Shorter")).not.toBeInTheDocument();
  });

  it("Give me an idea fires suggest_tweak async_cmd with correct existing_labels", async () => {
    render(TweaksTab, {
      tweaks: INITIAL_TWEAKS,
      llm: DEFAULT_LLM,
      defaultTweaks: DEFAULT_TWEAKS,
      onchange: vi.fn(),
    });
    const ideaBtns = screen.getAllByRole("button", { name: /give me an idea/i });
    await fireEvent.click(ideaBtns[0]!);

    const call = pycmd.mock.calls.find((c) =>
      (c[0] as string).startsWith("async_cmd:"),
    );
    expect(call).toBeDefined();
    const parsed = JSON.parse(
      (call![0] as string).slice("async_cmd:".length),
    ) as { op: string; payload: { existing_labels: string[]; llm_config: LlmConfig } };
    expect(parsed.op).toBe("suggest_tweak");
    expect(parsed.payload.existing_labels).toContain("Shorter");
    expect(parsed.payload.existing_labels).toContain("Longer");
    expect(parsed.payload.llm_config).toMatchObject({ provider: "openai" });
  });

  it("suggest_tweak result populates row label and prompt fields", async () => {
    render(TweaksTab, {
      tweaks: [{ label: "", prompt: "" }],
      llm: DEFAULT_LLM,
      defaultTweaks: DEFAULT_TWEAKS,
      onchange: vi.fn(),
    });
    const ideaBtn = screen.getByRole("button", { name: /give me an idea/i });
    await fireEvent.click(ideaBtn);

    const call = pycmd.mock.calls.find((c) =>
      (c[0] as string).startsWith("async_cmd:"),
    );
    const { id } = JSON.parse(
      (call![0] as string).slice("async_cmd:".length),
    ) as { id: string };

    handleAsyncDone({
      id,
      ok: true,
      result: { label: "More dramatic", prompt: "Rewrite with more drama" },
    });
    await Promise.resolve();
    await tick();

    expect(screen.getByDisplayValue("More dramatic")).toBeInTheDocument();
    expect(screen.getByDisplayValue("Rewrite with more drama")).toBeInTheDocument();
  });

  it("shows loading state on idea button while async op is pending", async () => {
    render(TweaksTab, {
      tweaks: INITIAL_TWEAKS,
      llm: DEFAULT_LLM,
      defaultTweaks: DEFAULT_TWEAKS,
      onchange: vi.fn(),
    });
    const ideaBtns = screen.getAllByRole("button", { name: /give me an idea/i });
    await fireEvent.click(ideaBtns[0]!);

    // Button should be disabled while pending
    expect(ideaBtns[0]!).toBeDisabled();
  });

  it("onchange fires with updated tweaks list when label changes", async () => {
    const onchange = vi.fn();
    render(TweaksTab, {
      tweaks: INITIAL_TWEAKS,
      llm: DEFAULT_LLM,
      defaultTweaks: DEFAULT_TWEAKS,
      onchange,
    });
    const labelInputs = screen.getAllByPlaceholderText(/button label/i);
    await fireEvent.input(labelInputs[0]!, { target: { value: "Briefer" } });

    expect(onchange).toHaveBeenCalledWith(
      expect.arrayContaining([
        expect.objectContaining({ label: "Briefer" }),
      ]),
    );
  });

  it("onchange fires with updated tweaks after remove", async () => {
    const onchange = vi.fn();
    render(TweaksTab, {
      tweaks: INITIAL_TWEAKS,
      llm: DEFAULT_LLM,
      defaultTweaks: DEFAULT_TWEAKS,
      onchange,
    });
    const removeBtns = screen.getAllByRole("button", { name: /remove/i });
    await fireEvent.click(removeBtns[0]!);

    const lastCall = onchange.mock.calls[onchange.mock.calls.length - 1]!;
    expect(lastCall[0]).toHaveLength(1);
    expect((lastCall[0] as Tweak[])[0]).toMatchObject({ label: "Longer" });
  });
});
