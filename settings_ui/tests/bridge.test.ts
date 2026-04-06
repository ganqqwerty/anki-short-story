/**
 * Tests for src/lib/bridge.ts
 *
 * Verifies that every exported function calls pycmd() with the correct
 * command string, and that registerCallbacks() installs the window.on* functions.
 */

import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  promptPreview,
  promptResetDefaults,
  promptSaveState,
  promptValidate,
  registerCallbacks,
  sendAsyncCmd,
  sendBridgeCommand,
  settingsCancel,
  settingsResetDefaults,
  settingsSave,
} from "../src/lib/bridge.js";
import type { Config } from "../src/lib/types.js";

const pycmd = (globalThis as unknown as Record<string, ReturnType<typeof vi.fn>>)["pycmd"]!;

describe("sendBridgeCommand", () => {
  it("calls pycmd with the given command string", () => {
    sendBridgeCommand("test_command");
    expect(pycmd).toHaveBeenCalledWith("test_command");
  });

  it("calls pycmd once per invocation", () => {
    sendBridgeCommand("cmd1");
    sendBridgeCommand("cmd2");
    expect(pycmd).toHaveBeenCalledTimes(2);
  });
});

describe("settingsSave", () => {
  it("sends settings_save: prefixed JSON", () => {
    const config = { _config_version: 1, llm: { provider: "openai" } } as unknown as Config;
    settingsSave(config);
    const call = pycmd.mock.calls[0]?.[0] ?? "";
    expect(call).toMatch(/^settings_save:/);
    const json = JSON.parse(call.slice("settings_save:".length)) as Config;
    expect(json._config_version).toBe(1);
  });
});

describe("settingsCancel", () => {
  it("sends exact settings_cancel command", () => {
    settingsCancel();
    expect(pycmd).toHaveBeenCalledWith("settings_cancel");
  });
});

describe("settingsResetDefaults", () => {
  it("sends exact settings_reset_defaults command", () => {
    settingsResetDefaults();
    expect(pycmd).toHaveBeenCalledWith("settings_reset_defaults");
  });
});

describe("sendAsyncCmd", () => {
  it("sends async_cmd: with id, op, payload as JSON", () => {
    sendAsyncCmd("job-1", "test_api", { provider: "openai" });
    const call = pycmd.mock.calls[0]?.[0] ?? "";
    expect(call).toMatch(/^async_cmd:/);
    const parsed = JSON.parse(call.slice("async_cmd:".length)) as {
      id: string;
      op: string;
      payload: unknown;
    };
    expect(parsed.id).toBe("job-1");
    expect(parsed.op).toBe("test_api");
    expect(parsed.payload).toEqual({ provider: "openai" });
  });
});

describe("promptValidate", () => {
  it("sends prompt_validate: with template, variables, and prompt context", () => {
    promptValidate("Hello {{Genre}}", [], {
      annotatedMode: true,
      targetLanguage: "German",
      translationLanguage: "English",
      promptCardFields: ["word", "sentence"],
    });
    const call = pycmd.mock.calls[0]?.[0] ?? "";
    expect(call).toMatch(/^prompt_validate:/);
    const parsed = JSON.parse(call.slice("prompt_validate:".length)) as {
      template: string;
      variables: unknown[];
      annotated_mode: boolean;
      target_language: string;
      translation_language: string;
      prompt_card_fields: string[];
    };
    expect(parsed.template).toBe("Hello {{Genre}}");
    expect(parsed.variables).toEqual([]);
    expect(parsed.annotated_mode).toBe(true);
    expect(parsed.target_language).toBe("German");
    expect(parsed.translation_language).toBe("English");
    expect(parsed.prompt_card_fields).toEqual(["word", "sentence"]);
  });
});

describe("promptPreview", () => {
  it("sends prompt_preview: with template, variables, and prompt context", () => {
    promptPreview("My template", [{ name: "x", values: ["a"], use_in_prompt: true }], {
      annotatedMode: false,
      targetLanguage: "",
      translationLanguage: "",
      promptCardFields: ["word"],
    });
    const call = pycmd.mock.calls[0]?.[0] ?? "";
    expect(call).toMatch(/^prompt_preview:/);
    const parsed = JSON.parse(call.slice("prompt_preview:".length)) as {
      template: string;
      variables: Array<{ name: string; values: string[]; use_in_prompt: boolean }>;
      prompt_card_fields: string[];
    };
    expect(parsed.template).toBe("My template");
    expect(parsed.variables).toEqual([{ name: "x", values: ["a"], use_in_prompt: true }]);
    expect(parsed.prompt_card_fields).toEqual(["word"]);
  });
});

describe("promptSaveState", () => {
  it("sends prompt_save_state: with template and variables", () => {
    promptSaveState("tmpl", []);
    const call = pycmd.mock.calls[0]?.[0] ?? "";
    expect(call).toMatch(/^prompt_save_state:/);
  });
});

describe("promptResetDefaults", () => {
  it("sends exact prompt_reset_defaults command", () => {
    promptResetDefaults();
    expect(pycmd).toHaveBeenCalledWith("prompt_reset_defaults");
  });
});

describe("registerCallbacks", () => {
  beforeEach(() => {
    delete window.onAsyncProgress;
    delete window.onAsyncDone;
    delete window.onValidationResult;
    delete window.onPreviewResult;
    delete window.onDefaultsLoaded;
    delete window.onSaveError;
  });

  it("registers onAsyncProgress on window", () => {
    const fn = vi.fn();
    registerCallbacks({ onAsyncProgress: fn });
    expect(window.onAsyncProgress).toBe(fn);
  });

  it("registers onAsyncDone on window", () => {
    const fn = vi.fn();
    registerCallbacks({ onAsyncDone: fn });
    expect(window.onAsyncDone).toBe(fn);
  });

  it("registers onValidationResult on window", () => {
    const fn = vi.fn();
    registerCallbacks({ onValidationResult: fn });
    expect(window.onValidationResult).toBe(fn);
  });

  it("registers onPreviewResult on window", () => {
    const fn = vi.fn();
    registerCallbacks({ onPreviewResult: fn });
    expect(window.onPreviewResult).toBe(fn);
  });

  it("registers onDefaultsLoaded on window", () => {
    const fn = vi.fn();
    registerCallbacks({ onDefaultsLoaded: fn });
    expect(window.onDefaultsLoaded).toBe(fn);
  });

  it("registers onSaveError on window", () => {
    const fn = vi.fn();
    registerCallbacks({ onSaveError: fn });
    expect(window.onSaveError).toBe(fn);
  });

  it("does not overwrite unspecified callbacks", () => {
    const existing = vi.fn();
    window.onAsyncProgress = existing;
    registerCallbacks({ onAsyncDone: vi.fn() });
    // onAsyncProgress should remain unchanged
    expect(window.onAsyncProgress).toBe(existing);
  });
});
