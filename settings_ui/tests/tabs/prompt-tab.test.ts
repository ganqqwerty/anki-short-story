/**
 * Tests for src/tabs/prompt-tab.svelte
 *
 * Written BEFORE implementation (test-first).
 * Covers: initial load, debounced save, validate, preview, reset, error display.
 */

import { describe, expect, it, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent } from "@testing-library/svelte";
import type { PromptCardField } from "../../src/lib/types.js";
import PromptTab from "../../src/tabs/prompt-tab.svelte";

const pycmd = (globalThis as unknown as Record<string, ReturnType<typeof vi.fn>>)["pycmd"]!;

describe("PromptTab", () => {
  const baseProps = {
    promptCardFields: ["word", "sentence"] as PromptCardField[],
    annotatedMode: false,
    targetLanguage: "",
    translationLanguage: "",
    onLanguageChange: vi.fn(),
    onPromptCardFieldsChange: vi.fn(),
  };

  it("renders template textarea with initial value", () => {
    render(PromptTab, {
      ...baseProps,
      template: "Hello {{Genre}}",
      variables: [],
      validationResult: null,
      previewResult: null,
      onTemplateChange: vi.fn(),
      onVariablesChange: vi.fn(),
    });
    const textarea = screen.getByLabelText(/Story Instructions/i);
    expect(textarea).toHaveValue("Hello {{Genre}}");
  });

  it("renders initial variables in the variable list", () => {
    render(PromptTab, {
      ...baseProps,
      template: "",
      variables: [{ name: "Mood", values: ["happy", "sad"], use_in_prompt: true }],
      validationResult: null,
      previewResult: null,
      onTemplateChange: vi.fn(),
      onVariablesChange: vi.fn(),
    });
    expect(screen.getByText("Mood")).toBeInTheDocument();
  });

  it("renders language inputs in the prompt tab", () => {
    render(PromptTab, {
      ...baseProps,
      template: "",
      variables: [],
      validationResult: null,
      previewResult: null,
      onTemplateChange: vi.fn(),
      onVariablesChange: vi.fn(),
    });

    expect(screen.getByLabelText(/story language/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/translation language/i)).toBeInTheDocument();
  });

  it("template change triggers promptSaveState after debounce", async () => {
    vi.useFakeTimers();
    render(PromptTab, {
      ...baseProps,
      template: "",
      variables: [],
      validationResult: null,
      previewResult: null,
      onTemplateChange: vi.fn(),
      onVariablesChange: vi.fn(),
    });

    const textarea = screen.getByLabelText(/Story Instructions/i);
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
      ...baseProps,
      template: "My template",
      variables: [{ name: "X", values: ["a"], use_in_prompt: false }],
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
    ) as {
      template: string;
      variables: unknown[];
      target_language: string;
      translation_language: string;
      prompt_card_fields: string[];
    };
    expect(payload.template).toBe("My template");
    expect(payload.variables).toEqual([{ name: "X", values: ["a"], use_in_prompt: false }]);
    expect(payload.target_language).toBe("");
    expect(payload.translation_language).toBe("");
    expect(payload.prompt_card_fields).toEqual(["word", "sentence"]);
  });

  it("language input changes bubble through the prompt tab", async () => {
    const onLanguageChange = vi.fn();
    render(PromptTab, {
      ...baseProps,
      targetLanguage: "German",
      translationLanguage: "English",
      template: "",
      variables: [],
      validationResult: null,
      previewResult: null,
      onTemplateChange: vi.fn(),
      onLanguageChange,
      onVariablesChange: vi.fn(),
    });

    await fireEvent.input(screen.getByLabelText(/story language/i), {
      target: { value: "Spanish" },
    });
    expect(onLanguageChange).toHaveBeenLastCalledWith({
      targetLanguage: "Spanish",
      translationLanguage: "English",
    });

    await fireEvent.input(screen.getByLabelText(/translation language/i), {
      target: { value: "French" },
    });
    expect(onLanguageChange).toHaveBeenLastCalledWith({
      targetLanguage: "German",
      translationLanguage: "French",
    });
  });

  it("Preview button calls promptPreview", async () => {
    render(PromptTab, {
      ...baseProps,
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

  it("Preview uses the updated prompt card fields immediately after sentence is toggled off", async () => {
    const onPromptCardFieldsChange = vi.fn();
    render(PromptTab, {
      ...baseProps,
      template: "Preview me",
      variables: [],
      validationResult: null,
      previewResult: null,
      onTemplateChange: vi.fn(),
      onVariablesChange: vi.fn(),
      onPromptCardFieldsChange,
    });

    await fireEvent.click(screen.getByLabelText("sentence"));

    expect(onPromptCardFieldsChange).toHaveBeenLastCalledWith(["word"]);

    await fireEvent.click(screen.getByRole("button", { name: /preview/i }));

    const previewCalls = pycmd.mock.calls.filter((call: unknown[]) =>
      (call[0] as string).startsWith("prompt_preview:"),
    );
    const previewCall = previewCalls[previewCalls.length - 1];
    expect(previewCall).toBeDefined();

    const payload = JSON.parse(
      (previewCall![0] as string).slice("prompt_preview:".length),
    ) as { prompt_card_fields: string[] };
    expect(payload.prompt_card_fields).toEqual(["word"]);
  });

  it("preview shows only chosen values returned for use-in-prompt variables", async () => {
    render(PromptTab, {
      ...baseProps,
      template: "Preview me",
      variables: [
        { name: "Mood", values: ["happy"], use_in_prompt: true },
        { name: "Genre", values: ["comedy"], use_in_prompt: false },
      ],
      validationResult: null,
      previewResult: {
        prompt_text: "happy / comedy",
        variable_choices: { Mood: "happy", Genre: "comedy" },
      },
      onTemplateChange: vi.fn(),
      onVariablesChange: vi.fn(),
    });

    await fireEvent.click(screen.getByRole("button", { name: /preview/i }));

    expect(screen.getByText("Chosen values for this preview:")).toBeInTheDocument();
    expect(screen.getByText("Mood =")).toBeInTheDocument();
    expect(screen.queryByText("Genre =")).not.toBeInTheDocument();
    expect(screen.getByText("happy / comedy")).toBeInTheDocument();
  });

  it("Reset All button calls promptResetDefaults", async () => {
    render(PromptTab, {
      ...baseProps,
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
      ...baseProps,
      template: "bad template",
      variables: [],
      validationResult: { valid: false, message: "Syntax error at line 1" },
      previewResult: null,
      onTemplateChange: vi.fn(),
      onVariablesChange: vi.fn(),
    });

    expect(screen.getByText("Syntax error at line 1")).toBeInTheDocument();
  });

  it("toggling Use in prompt updates variables through the prompt tab", async () => {
    const onVariablesChange = vi.fn();
    render(PromptTab, {
      ...baseProps,
      template: "",
      variables: [{ name: "Mood", values: ["happy", "sad"], use_in_prompt: false }],
      validationResult: null,
      previewResult: null,
      onTemplateChange: vi.fn(),
      onVariablesChange,
    });

    const checkbox = screen.getByLabelText("Use Mood in prompt");
    await fireEvent.click(checkbox);

    expect(onVariablesChange).toHaveBeenCalledWith([
      { name: "Mood", values: ["happy", "sad"], use_in_prompt: true },
    ]);
  });

  it("editing possible values propagates through onVariablesChange and promptSaveState", async () => {
    vi.useFakeTimers();
    const onVariablesChange = vi.fn();
    render(PromptTab, {
      ...baseProps,
      template: "Keep it moody",
      variables: [{ name: "Mood", values: ["happy"], use_in_prompt: false }],
      validationResult: null,
      previewResult: null,
      onTemplateChange: vi.fn(),
      onVariablesChange,
    });

    await fireEvent.click(screen.getByText("Mood"));

    const input = screen.getByDisplayValue("happy");
    await fireEvent.input(input, { target: { value: "  stormy  " } });
    await fireEvent.blur(input);

    expect(onVariablesChange).toHaveBeenCalledWith([
      { name: "Mood", values: ["stormy"], use_in_prompt: false },
    ]);

    vi.advanceTimersByTime(350);

    const saveCalls = pycmd.mock.calls.filter(
      (call: unknown[]) => (call[0] as string).startsWith("prompt_save_state:"),
    );
    const saveCall = saveCalls[saveCalls.length - 1];
    expect(saveCall).toBeDefined();
    const payload = JSON.parse(
      (saveCall![0] as string).slice("prompt_save_state:".length),
    ) as { template: string; variables: Array<{ name: string; values: string[]; use_in_prompt: boolean }> };
    expect(payload).toEqual({
      template: "Keep it moody",
      variables: [{ name: "Mood", values: ["stormy"], use_in_prompt: false }],
    });

    vi.useRealTimers();
  });
});
