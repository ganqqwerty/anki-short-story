/**
 * Tests for src/components/note-type-mapping.svelte
 *
 * Written BEFORE implementation (test-first).
 * Covers: renders name, shows fields, pre-selects mapping, fires onMappingChange.
 */

import { afterEach, describe, expect, it, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/svelte";
import { tick } from "svelte";
import { handleAsyncDone, _clearPendingForTest } from "../../src/lib/async-jobs.js";
import type { FieldMapping, LlmConfig, NoteType } from "../../src/lib/types.js";
import NoteTypeMapping from "../../src/components/note-type-mapping.svelte";

const pycmd = (globalThis as unknown as Record<string, ReturnType<typeof vi.fn>>)["pycmd"]!;

const NOTE_TYPE: NoteType = {
  id: 1001,
  name: "Basic Japanese",
  fields: ["Front", "Back", "Notes"],
};

const DEFAULT_LLM: LlmConfig = {
  provider: "openai",
  api_key: "sk-test",
  model: "gpt-4o-mini",
  prompt_template: "",
  prompt_card_fields: ["word", "sentence"],
  max_tokens: 1000,
  max_prompt_tokens: 20000,
};

const COMPLETE_MAPPING: FieldMapping = {
  target_word: "Front",
  definition: "Back",
  target_sentence: "Notes",
};

afterEach(() => {
  _clearPendingForTest();
});

describe("NoteTypeMapping", () => {
  it("renders the note type name", () => {
    render(NoteTypeMapping, {
      noteType: NOTE_TYPE,
      mapping: null,
      llm: DEFAULT_LLM,
      onMappingChange: vi.fn(),
    });
    expect(screen.getByText("Basic Japanese")).toBeInTheDocument();
  });

  it("shows all field names as options in each select", () => {
    render(NoteTypeMapping, {
      noteType: NOTE_TYPE,
      mapping: null,
      llm: DEFAULT_LLM,
      onMappingChange: vi.fn(),
    });
    // Each field appears once per select (3 selects × 3 fields = 9 options total)
    expect(screen.getAllByRole("option", { name: "Front" })).toHaveLength(3);
    expect(screen.getAllByRole("option", { name: "Back" })).toHaveLength(3);
    expect(screen.getAllByRole("option", { name: "Notes" })).toHaveLength(3);
  });

  it("pre-selects saved mapping values", () => {
    render(NoteTypeMapping, {
      noteType: NOTE_TYPE,
      mapping: COMPLETE_MAPPING,
      llm: DEFAULT_LLM,
      onMappingChange: vi.fn(),
    });
    expect(screen.getByRole("combobox", { name: /target word/i })).toHaveValue("Front");
    expect(screen.getByRole("combobox", { name: /definition/i })).toHaveValue("Back");
    expect(screen.getByRole("combobox", { name: /sentence/i })).toHaveValue("Notes");
  });

  it("fires onMappingChange with complete mapping when all combos are set", async () => {
    const onMappingChange = vi.fn();
    render(NoteTypeMapping, {
      noteType: NOTE_TYPE,
      mapping: null,
      llm: DEFAULT_LLM,
      onMappingChange,
    });
    await fireEvent.change(screen.getByRole("combobox", { name: /target word/i }), {
      target: { value: "Front" },
    });
    await fireEvent.change(screen.getByRole("combobox", { name: /definition/i }), {
      target: { value: "Back" },
    });
    await fireEvent.change(screen.getByRole("combobox", { name: /sentence/i }), {
      target: { value: "Notes" },
    });
    expect(onMappingChange).toHaveBeenLastCalledWith(NOTE_TYPE.id, COMPLETE_MAPPING);
  });

  it("updates dropdowns when mapping prop changes from null to complete mapping", async () => {
    const { rerender } = render(NoteTypeMapping, {
      noteType: NOTE_TYPE,
      mapping: null,
      llm: DEFAULT_LLM,
      onMappingChange: vi.fn(),
    });

    expect(screen.getByRole("combobox", { name: /target word/i })).toHaveValue("(not mapped)");
    expect(screen.getByRole("combobox", { name: /definition/i })).toHaveValue("(not mapped)");
    expect(screen.getByRole("combobox", { name: /sentence/i })).toHaveValue("(not mapped)");

    await rerender({
      noteType: NOTE_TYPE,
      mapping: COMPLETE_MAPPING,
      llm: DEFAULT_LLM,
      onMappingChange: vi.fn(),
    });
    await tick();

    expect(screen.getByRole("combobox", { name: /target word/i })).toHaveValue("Front");
    expect(screen.getByRole("combobox", { name: /definition/i })).toHaveValue("Back");
    expect(screen.getByRole("combobox", { name: /sentence/i })).toHaveValue("Notes");
  });
});
