import { describe, expect, it, vi } from "vitest";
import { previewTemplate, resetDefaults, saveState, validateTemplate } from "../src/bridge.js";

describe("bridge", () => {
  it("saveState calls pycmd with correct string", () => {
    const template = "{{ Genre }} story";
    const variables = [{ name: "Genre", values: ["comedy"] }];
    saveState(template, variables);
    const expected = `prompt_save_state:${JSON.stringify({ template, variables })}`;
    expect(global.pycmd).toHaveBeenCalledWith(expected);
  });

  it("validateTemplate calls pycmd with correct string", () => {
    const template = "{{ Genre }}";
    const variables = [];
    validateTemplate(template, variables);
    const expected = `prompt_validate:${JSON.stringify({ template, variables })}`;
    expect(global.pycmd).toHaveBeenCalledWith(expected);
  });

  it("previewTemplate calls pycmd with correct string", () => {
    const template = "{{ Mood }} story";
    const variables = [{ name: "Mood", values: ["tense"] }];
    previewTemplate(template, variables);
    const expected = `prompt_preview:${JSON.stringify({ template, variables })}`;
    expect(global.pycmd).toHaveBeenCalledWith(expected);
  });

  it("resetDefaults calls pycmd with correct string", () => {
    resetDefaults();
    expect(global.pycmd).toHaveBeenCalledWith("prompt_reset_defaults");
  });

  it("saveState serialises empty variables array correctly", () => {
    saveState("template", []);
    const expected = `prompt_save_state:${JSON.stringify({ template: "template", variables: [] })}`;
    expect(global.pycmd).toHaveBeenCalledWith(expected);
  });
});
