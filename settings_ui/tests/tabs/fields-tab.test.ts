/**
 * Tests for src/tabs/fields-tab.svelte
 *
 * Written BEFORE implementation (test-first).
 * Covers: renders note types, auto-detect flow, map-all, propagates mappings.
 */

import { afterEach, describe, expect, it, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/svelte";
import { tick } from "svelte";
import { handleAsyncDone, _clearPendingForTest } from "../../src/lib/async-jobs.js";
import type { FieldMapping, LlmConfig, NoteType } from "../../src/lib/types.js";
import FieldsTab from "../../src/tabs/fields-tab.svelte";

const pycmd = (globalThis as unknown as Record<string, ReturnType<typeof vi.fn>>)["pycmd"]!;

const NT1: NoteType = { id: 1001, name: "Basic", fields: ["Front", "Back", "Notes"] };
const NT2: NoteType = {
  id: 1002,
  name: "Advanced",
  fields: ["Word", "Definition", "Example"],
};
const NOTE_TYPES = [NT1, NT2];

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

describe("FieldsTab", () => {
  it("renders a section for each note type", () => {
    render(FieldsTab, {
      noteTypes: NOTE_TYPES,
      mappings: {},
      llm: DEFAULT_LLM,
      onchange: vi.fn(),
    });
    expect(screen.getByText("Basic")).toBeInTheDocument();
    expect(screen.getByText("Advanced")).toBeInTheDocument();
  });

  it("auto-detect fires async_cmd with op=auto_map_field and correct model_id", async () => {
    render(FieldsTab, {
      noteTypes: [NT1],
      mappings: {},
      llm: DEFAULT_LLM,
      onchange: vi.fn(),
    });
    await fireEvent.click(screen.getByRole("button", { name: /auto-detect/i }));

    const call = pycmd.mock.calls.find((c) =>
      (c[0] as string).startsWith("async_cmd:"),
    );
    expect(call).toBeDefined();
    const parsed = JSON.parse(
      (call![0] as string).slice("async_cmd:".length),
    ) as { op: string; payload: { model_id: number } };
    expect(parsed.op).toBe("auto_map_field");
    expect(parsed.payload.model_id).toBe(NT1.id);
  });

  it("auto-detect button is disabled while pending", async () => {
    render(FieldsTab, {
      noteTypes: [NT1],
      mappings: {},
      llm: DEFAULT_LLM,
      onchange: vi.fn(),
    });
    const btn = screen.getByRole("button", { name: /auto-detect/i });
    await fireEvent.click(btn);
    expect(btn).toBeDisabled();
  });

  it("applies mapping result to selects after async done", async () => {
    render(FieldsTab, {
      noteTypes: [NT1],
      mappings: {},
      llm: DEFAULT_LLM,
      onchange: vi.fn(),
    });
    await fireEvent.click(screen.getByRole("button", { name: /auto-detect/i }));

    const call = pycmd.mock.calls.find((c) =>
      (c[0] as string).startsWith("async_cmd:"),
    );
    const { id } = JSON.parse(
      (call![0] as string).slice("async_cmd:".length),
    ) as { id: string };

    handleAsyncDone({
      id,
      ok: true,
      result: {
        mapping: { target_word: "Front", definition: "Back", target_sentence: "Notes" },
        not_language: false,
        error: null,
      },
    });
    await Promise.resolve();
    await tick();

    expect(screen.getByRole("combobox", { name: /target word/i })).toHaveValue("Front");
    expect(screen.getByRole("combobox", { name: /definition/i })).toHaveValue("Back");
    expect(screen.getByRole("combobox", { name: /sentence/i })).toHaveValue("Notes");
  });

  it("shows skipped message when not_language is true", async () => {
    render(FieldsTab, {
      noteTypes: [NT1],
      mappings: {},
      llm: DEFAULT_LLM,
      onchange: vi.fn(),
    });
    await fireEvent.click(screen.getByRole("button", { name: /auto-detect/i }));

    const call = pycmd.mock.calls.find((c) =>
      (c[0] as string).startsWith("async_cmd:"),
    );
    const { id } = JSON.parse(
      (call![0] as string).slice("async_cmd:".length),
    ) as { id: string };

    handleAsyncDone({ id, ok: true, result: { mapping: null, not_language: true, error: null } });
    await Promise.resolve();
    await tick();

    expect(screen.getByText(/skipped/i)).toBeInTheDocument();
  });

  it("map-all fires one async_cmd per note type", async () => {
    render(FieldsTab, {
      noteTypes: NOTE_TYPES,
      mappings: {},
      llm: DEFAULT_LLM,
      onchange: vi.fn(),
    });
    await fireEvent.click(screen.getByRole("button", { name: /map all/i }));

    const asyncCalls = pycmd.mock.calls.filter((c) =>
      (c[0] as string).startsWith("async_cmd:"),
    );
    expect(asyncCalls).toHaveLength(NOTE_TYPES.length);
  });

  it("map-all shows error when result has error field", async () => {
    render(FieldsTab, {
      noteTypes: NOTE_TYPES,
      mappings: {},
      llm: DEFAULT_LLM,
      onchange: vi.fn(),
    });
    await fireEvent.click(screen.getByRole("button", { name: /map all/i }));

    const asyncCalls = pycmd.mock.calls.filter((c) =>
      (c[0] as string).startsWith("async_cmd:"),
    );
    const ids = asyncCalls.map((c) => {
      const { id } = JSON.parse((c[0] as string).slice("async_cmd:".length)) as { id: string };
      return id;
    });

    ids.forEach((id) => {
      handleAsyncDone({
        id,
        ok: true,
        result: { mapping: null, not_language: false, error: "Authentication failed for openai." },
      });
    });
    // Promise.allSettled needs an extra microtask hop beyond individual promise resolution
    await Promise.resolve();
    await Promise.resolve();
    await tick();

    expect(screen.getByText(/Authentication failed for openai\./)).toBeInTheDocument();
  });

  it("map-all applies mappings to selects for all note types", async () => {
    render(FieldsTab, {
      noteTypes: NOTE_TYPES,
      mappings: {},
      llm: DEFAULT_LLM,
      onchange: vi.fn(),
    });
    await fireEvent.click(screen.getByRole("button", { name: /map all/i }));

    const asyncCalls = pycmd.mock.calls.filter((c) =>
      (c[0] as string).startsWith("async_cmd:"),
    );
    const parsedCalls = asyncCalls.map((c) => {
      return JSON.parse((c[0] as string).slice("async_cmd:".length)) as {
        id: string;
        payload: { model_id: number };
      };
    });

    const mappings: Record<number, { target_word: string; definition: string; target_sentence: string }> = {
      [NT1.id]: { target_word: "Front", definition: "Back", target_sentence: "Notes" },
      [NT2.id]: { target_word: "Word", definition: "Definition", target_sentence: "Example" },
    };

    parsedCalls.forEach(({ id, payload }) => {
      handleAsyncDone({
        id,
        ok: true,
        result: { mapping: mappings[payload.model_id], not_language: false, error: null },
      });
    });
    // Promise.allSettled needs extra microtask hops; $effect in child needs extra tick
    await Promise.resolve();
    await Promise.resolve();
    await tick();
    await tick();

    const twSelects = screen.getAllByRole("combobox", { name: /target word/i });
    const defSelects = screen.getAllByRole("combobox", { name: /definition/i });
    const sentSelects = screen.getAllByRole("combobox", { name: /sentence/i });

    expect(twSelects[0]).toHaveValue("Front");
    expect(defSelects[0]).toHaveValue("Back");
    expect(sentSelects[0]).toHaveValue("Notes");
    expect(twSelects[1]).toHaveValue("Word");
    expect(defSelects[1]).toHaveValue("Definition");
    expect(sentSelects[1]).toHaveValue("Example");
  });

  it("propagates complete mapping via onchange", async () => {
    const onchange = vi.fn();
    render(FieldsTab, {
      noteTypes: [NT1],
      mappings: {},
      llm: DEFAULT_LLM,
      onchange,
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
    expect(onchange).toHaveBeenLastCalledWith({
      [String(NT1.id)]: { target_word: "Front", definition: "Back", target_sentence: "Notes" },
    });
  });

  describe("search filtering", () => {
    function renderWithBothNoteTypes() {
      return render(FieldsTab, {
        noteTypes: NOTE_TYPES,
        mappings: {},
        llm: DEFAULT_LLM,
        onchange: vi.fn(),
      });
    }

    it("filters note types by name", async () => {
      renderWithBothNoteTypes();
      const input = screen.getByPlaceholderText("Search note types...");
      await fireEvent.input(input, { target: { value: "Basic" } });
      await tick();

      expect(screen.queryByText("Basic")).toBeInTheDocument();
      expect(screen.queryByText("Advanced")).not.toBeInTheDocument();
    });

    it("filters by field name by default", async () => {
      renderWithBothNoteTypes();
      const input = screen.getByPlaceholderText("Search note types...");
      await fireEvent.input(input, { target: { value: "Example" } });
      await tick();

      // NT2 has "Example" field, NT1 does not
      expect(screen.queryByText("Advanced")).toBeInTheDocument();
      expect(screen.queryByText("Basic")).not.toBeInTheDocument();
    });

    it("checkbox restricts search to note type name only", async () => {
      renderWithBothNoteTypes();
      const input = screen.getByPlaceholderText("Search note types...");
      const checkbox = screen.getByLabelText(/note type only/i);

      await fireEvent.click(checkbox);
      await fireEvent.input(input, { target: { value: "Example" } });
      await tick();

      // No note type is named "Example", so neither should appear
      expect(screen.queryByText("Basic")).not.toBeInTheDocument();
      expect(screen.queryByText("Advanced")).not.toBeInTheDocument();
    });

    it("empty search shows all note types", async () => {
      renderWithBothNoteTypes();
      const input = screen.getByPlaceholderText("Search note types...");

      // Type something, then clear
      await fireEvent.input(input, { target: { value: "Basic" } });
      await tick();
      await fireEvent.input(input, { target: { value: "" } });
      await tick();

      expect(screen.queryByText("Basic")).toBeInTheDocument();
      expect(screen.queryByText("Advanced")).toBeInTheDocument();
    });

    it("search is case-insensitive", async () => {
      renderWithBothNoteTypes();
      const input = screen.getByPlaceholderText("Search note types...");
      await fireEvent.input(input, { target: { value: "basic" } });
      await tick();

      expect(screen.queryByText("Basic")).toBeInTheDocument();
      expect(screen.queryByText("Advanced")).not.toBeInTheDocument();
    });
  });

  it("shows error message on auto-detect failure", async () => {
    render(FieldsTab, {
      noteTypes: [NT1],
      mappings: {},
      llm: DEFAULT_LLM,
      onchange: vi.fn(),
    });
    await fireEvent.click(screen.getByRole("button", { name: /auto-detect/i }));

    const call = pycmd.mock.calls.find((c) =>
      (c[0] as string).startsWith("async_cmd:"),
    );
    const { id } = JSON.parse(
      (call![0] as string).slice("async_cmd:".length),
    ) as { id: string };

    handleAsyncDone({ id, ok: false, error: "API key invalid" });
    await Promise.resolve();
    await tick();

    expect(screen.getByText(/API key invalid/)).toBeInTheDocument();
  });
});
