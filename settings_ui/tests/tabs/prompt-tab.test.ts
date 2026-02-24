/**
 * Tests for src/tabs/prompt-tab.svelte
 *
 * Written BEFORE implementation (test-first).
 * Covers: initial load, debounced save, validate, preview, reset, error display.
 */

import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent } from "@testing-library/svelte";
import PromptTab from "../../src/tabs/prompt-tab.svelte";

const pycmd = (globalThis as unknown as Record<string, ReturnType<typeof vi.fn>>)["pycmd"]!;

describe("PromptTab", () => {
  it("renders template textarea with initial value", () => {
    render(PromptTab, {
      template: "Hello {{card.word}}",
      variables: [],
      validationResult: null,
      previewResult: null,
      onTemplateChange: vi.fn(),
      onVariablesChange: vi.fn(),
    });
    const textarea = screen.getByLabelText(/Prompt Template/i);
    expect(textarea).toHaveValue("Hello {{card.word}}");
  });

  it("renders initial variables in the variable list", () => {
    render(PromptTab, {
      template: "",
      variables: [{ name: "Mood", values: ["happy", "sad"] }],
      validationResult: null,
      previewResult: null,
      onTemplateChange: vi.fn(),
      onVariablesChange: vi.fn(),
    });
    expect(screen.getByText("Mood")).toBeInTheDocument();
  });

  it("template change triggers promptSaveState after debounce", async () => {
    vi.useFakeTimers();
    render(PromptTab, {
      template: "",
      variables: [],
      validationResult: null,
      previewResult: null,
      onTemplateChange: vi.fn(),
      onVariablesChange: vi.fn(),
    });

    const textarea = screen.getByLabelText(/Prompt Template/i);
    await fireEvent.input(textarea, { target: { value: "new template" } });

    // Not yet — debounce pending
    const beforeCalls = pycmd.mock.calls.filter((c) =>
      (c[0] as string).startsWith("prompt_save_state:"),
    );
    expect(beforeCalls).toHaveLength(0);

    vi.advanceTimersByTime(350);

    const afterCalls = pycmd.mock.calls.filter((c) =>
      (c[0] as string).startsWith("prompt_save_state:"),
    );
    expect(afterCalls.length).toBeGreaterThan(0);
    vi.useRealTimers();
  });

  it("Validate button calls promptValidate with current template and variables", async () => {
    render(PromptTab, {
      template: "My template",
      variables: [{ name: "X", values: ["a"] }],
      validationResult: null,
      previewResult: null,
      onTemplateChange: vi.fn(),
      onVariablesChange: vi.fn(),
    });

    const btn = screen.getByRole("button", { name: /validate/i });
    await fireEvent.click(btn);

    const call = pycmd.mock.calls.find((c) =>
      (c[0] as string).startsWith("prompt_validate:"),
    );
    expect(call).toBeDefined();
    const payload = JSON.parse(
      (call![0] as string).slice("prompt_validate:".length),
    ) as { template: string; variables: unknown[] };
    expect(payload.template).toBe("My template");
    expect(payload.variables).toEqual([{ name: "X", values: ["a"] }]);
  });

  it("Preview button calls promptPreview", async () => {
    render(PromptTab, {
      template: "Preview me",
      variables: [],
      validationResult: null,
      previewResult: null,
      onTemplateChange: vi.fn(),
      onVariablesChange: vi.fn(),
    });

    const btn = screen.getByRole("button", { name: /preview/i });
    await fireEvent.click(btn);

    expect(pycmd).toHaveBeenCalledWith(
      expect.stringContaining("prompt_preview:"),
    );
  });

  it("Reset All button calls promptResetDefaults", async () => {
    render(PromptTab, {
      template: "",
      variables: [],
      validationResult: null,
      previewResult: null,
      onTemplateChange: vi.fn(),
      onVariablesChange: vi.fn(),
    });

    const btn = screen.getByRole("button", { name: /reset all/i });
    await fireEvent.click(btn);

    expect(pycmd).toHaveBeenCalledWith("prompt_reset_defaults");
  });

  it("shows validation error when validationResult is invalid", () => {
    render(PromptTab, {
      template: "bad template",
      variables: [],
      validationResult: { valid: false, message: "Syntax error at line 1" },
      previewResult: null,
      onTemplateChange: vi.fn(),
      onVariablesChange: vi.fn(),
    });

    expect(screen.getByText("Syntax error at line 1")).toBeInTheDocument();
  });
});
