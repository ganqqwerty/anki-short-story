/**
 * Tests for src/tabs/params-tab.svelte
 *
 * Written BEFORE implementation (test-first).
 * Covers: limit dropdown, days back input, checkboxes, log path, clipboard, open folder.
 */

import { afterEach, describe, expect, it, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/svelte";
import { tick } from "svelte";
import {
  handleAsyncDone,
  _clearPendingForTest,
} from "../../src/lib/async-jobs.js";
import type { CardSelection } from "../../src/lib/types.js";
import ParamsTab from "../../src/tabs/params-tab.svelte";

const pycmd = (globalThis as unknown as Record<string, ReturnType<typeof vi.fn>>)["pycmd"]!;

const DEFAULT_CARD_SELECTION: CardSelection = {
  limit: 10,
  days_back: 0,
  strategy: "again_and_hard",
  suspended: "exclude",
  randomize_order: false,
};

const DEFAULT_PROPS = {
  cardSelection: DEFAULT_CARD_SELECTION,
  showStoryOnCongrats: true,
  debugLogging: false,
  clickableWords: true,
  alwaysHoboMode: false,
  cardViewMode: "compact" as "compact" | "detailed",
  logFilePath: "/path/to/anki_short_story.log",
  addonDir: "/path/to/addon",
  onchange: vi.fn(),
};

afterEach(() => {
  _clearPendingForTest();
  pycmd.mockClear();
  vi.restoreAllMocks();
});

describe("ParamsTab", () => {
  it("limit dropdown renders with options 5/10/15 and pre-selects saved value", () => {
    render(ParamsTab, { ...DEFAULT_PROPS, cardSelection: { ...DEFAULT_CARD_SELECTION, limit: 10 } });

    const select = screen.getByRole("combobox", { name: /number of words/i });
    expect(select).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "5" })).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "10" })).toBeInTheDocument();
    expect(screen.getByRole("option", { name: "15" })).toBeInTheDocument();
    expect(select).toHaveValue("10");
  });

  it("days back input pre-fills saved value", () => {
    render(ParamsTab, { ...DEFAULT_PROPS, cardSelection: { ...DEFAULT_CARD_SELECTION, days_back: 3 } });
    const input = screen.getByRole("spinbutton");
    expect(input).toHaveValue(3);
  });

  it("all 5 checkboxes render with correct initial checked states", () => {
    render(ParamsTab, {
      ...DEFAULT_PROPS,
      showStoryOnCongrats: true,
      debugLogging: false,
      clickableWords: true,
      alwaysHoboMode: false,
      cardSelection: { ...DEFAULT_CARD_SELECTION, randomize_order: false },
    });

    expect(screen.getByRole("checkbox", { name: /show story dialog/i })).toBeChecked();
    expect(screen.getByRole("checkbox", { name: /random order/i })).not.toBeChecked();
    expect(screen.getByRole("checkbox", { name: /clickable/i })).toBeChecked();
    expect(screen.getByRole("checkbox", { name: /hobo mode/i })).not.toBeChecked();
    expect(screen.getByRole("checkbox", { name: /debug logging/i })).not.toBeChecked();
  });

  it("checkbox change propagates via onchange", async () => {
    const onchange = vi.fn();
    render(ParamsTab, { ...DEFAULT_PROPS, onchange });

    const cb = screen.getByRole("checkbox", { name: /show story dialog/i });
    await fireEvent.click(cb);

    expect(onchange).toHaveBeenCalledWith(
      expect.objectContaining({ showStoryOnCongrats: false }),
    );
  });

  it("log path displayed as static text", () => {
    render(ParamsTab, { ...DEFAULT_PROPS, logFilePath: "/logs/anki_short_story.log" });
    expect(screen.getByText("/logs/anki_short_story.log")).toBeInTheDocument();
  });

  it("Copy Log Path calls clipboard API", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      value: { writeText },
      configurable: true,
    });

    render(ParamsTab, { ...DEFAULT_PROPS, logFilePath: "/logs/anki_short_story.log" });
    const btn = screen.getByRole("button", { name: /copy log path/i });
    await fireEvent.click(btn);

    expect(writeText).toHaveBeenCalledWith("/logs/anki_short_story.log");
  });

  it("Open Log Folder fires open_log_folder async_cmd", async () => {
    render(ParamsTab, { ...DEFAULT_PROPS, addonDir: "/addon/dir" });
    const btn = screen.getByRole("button", { name: /open log folder/i });
    await fireEvent.click(btn);

    const call = pycmd.mock.calls.find((c) =>
      (c[0] as string).startsWith("async_cmd:"),
    );
    expect(call).toBeDefined();
    const parsed = JSON.parse(
      (call![0] as string).slice("async_cmd:".length),
    ) as { op: string; payload: { addon_dir: string } };
    expect(parsed.op).toBe("open_log_folder");
    expect(parsed.payload.addon_dir).toBe("/addon/dir");
  });

  it("limit change propagates via onchange", async () => {
    const onchange = vi.fn();
    render(ParamsTab, { ...DEFAULT_PROPS, onchange });

    const select = screen.getByRole("combobox", { name: /number of words/i });
    await fireEvent.change(select, { target: { value: "15" } });

    expect(onchange).toHaveBeenCalledWith(
      expect.objectContaining({
        cardSelection: expect.objectContaining({ limit: 15 }),
      }),
    );
  });

  it("card view mode dropdown renders with Compact/Detailed options", () => {
    render(ParamsTab, { ...DEFAULT_PROPS });

    const select = screen.getByRole("combobox", { name: /card display/i });
    expect(select).toBeInTheDocument();
    expect(screen.getByRole("option", { name: /compact/i })).toBeInTheDocument();
    expect(screen.getByRole("option", { name: /detailed/i })).toBeInTheDocument();
    expect(select).toHaveValue("compact");
  });

  it("card view mode pre-selects saved value", () => {
    render(ParamsTab, { ...DEFAULT_PROPS, cardViewMode: "detailed" as const });

    const select = screen.getByRole("combobox", { name: /card display/i });
    expect(select).toHaveValue("detailed");
  });

  it("card view mode change propagates via onchange", async () => {
    const onchange = vi.fn();
    render(ParamsTab, { ...DEFAULT_PROPS, onchange });

    const select = screen.getByRole("combobox", { name: /card display/i });
    await fireEvent.change(select, { target: { value: "detailed" } });

    expect(onchange).toHaveBeenCalledWith(
      expect.objectContaining({ cardViewMode: "detailed" }),
    );
  });

  it("async done after open_log_folder succeeds silently", async () => {
    render(ParamsTab, { ...DEFAULT_PROPS });
    const btn = screen.getByRole("button", { name: /open log folder/i });
    await fireEvent.click(btn);

    const call = pycmd.mock.calls.find((c) =>
      (c[0] as string).startsWith("async_cmd:"),
    );
    const { id } = JSON.parse(
      (call![0] as string).slice("async_cmd:".length),
    ) as { id: string };

    // Should not throw
    handleAsyncDone({ id, ok: true, result: null });
    await Promise.resolve();
    await tick();

    // Button should be re-enabled after completion
    expect(btn).not.toBeDisabled();
  });
});
