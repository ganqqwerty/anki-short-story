import { fireEvent, render, screen, waitFor } from "@testing-library/svelte";
import App from "../src/App.svelte";
import type { InitialState } from "../src/lib/types.js";
import { pycmdMock } from "./setup";

function makeInitialState(overrides?: Partial<InitialState>): InitialState {
  return {
    config: {
      mappings: {
        Basic: {
          target_word: "Front",
          definition: "Back",
          target_sentence: "Sentence",
        },
      },
      card_selection: {
        limit: 10,
        days_back: 0,
        strategy: "most_fails",
        suspended: "exclude",
        randomize_order: true,
      },
      llm: {
        provider: "openai",
        api_key: "secret",
        model: "gpt-4o-mini",
        prompt_template: "Old template",
        prompt_card_fields: ["word", "sentence"],
        max_tokens: 1000,
        max_prompt_tokens: 4000,
      },
      tts: {
        provider: "",
        auto_generate: false,
        openai: { api_key: "", voice: "alloy", model: "gpt-4o-mini-tts" },
        elevenlabs: { api_key: "", voice_id: "", voice_name: "", model: "eleven_multilingual_v2" },
        gemini: { api_key: "", voice: "Aoede", model: "gemini-2.5-flash-preview-tts" },
      },
      prompt_variables: [],
      show_story_on_congrats: true,
      always_show_hobo_mode: false,
      card_view_mode: "compact",
      debug_logging: false,
      tweaks: [],
      annotated_mode: false,
      target_language: "German",
      translation_language: "English",
      tooltip_trigger: "click",
    },
    note_types: [
      { id: 1, name: "Basic", fields: ["Front", "Back", "Sentence"] },
    ],
    providers: [
      {
        key: "openai",
        label: "OpenAI",
        api_key_label: "OpenAI API Key:",
        default_model: "gpt-4o-mini",
        api_key_url: "https://platform.openai.com/api-keys",
        pricing_url: "https://openai.com/api/pricing/",
        supports_structured_output: true,
      },
      {
        key: "anthropic",
        label: "Anthropic",
        api_key_label: "Anthropic API Key:",
        default_model: "claude-sonnet-4-5",
        api_key_url: "https://console.anthropic.com/settings/keys",
        pricing_url: "https://www.anthropic.com/pricing",
        supports_structured_output: false,
      },
    ],
    tts_providers: [
      {
        key: "",
        label: "Disabled",
        api_key_label: "API Key:",
        default_model: "",
        api_key_url: "",
        pricing_url: "",
      },
    ],
    addon_dir: "/tmp/addon",
    log_file_path: "/tmp/addon/anki_short_story.log",
    version: "1.2.3",
    ...overrides,
  };
}

describe("Settings App", () => {
  it("registers callbacks and switches tabs", async () => {
    window.__INITIAL_STATE__ = makeInitialState();
    render(App);

    expect(window.onAsyncProgress).toEqual(expect.any(Function));
    expect(window.onAsyncDone).toEqual(expect.any(Function));
    expect(window.onValidationResult).toEqual(expect.any(Function));
    expect(window.onPreviewResult).toEqual(expect.any(Function));
    expect(window.onDefaultsLoaded).toEqual(expect.any(Function));
    expect(window.onSaveError).toEqual(expect.any(Function));

    await fireEvent.click(screen.getByRole("tab", { name: "Prompt" }));
    expect(screen.getByLabelText(/story language/i)).toBeInTheDocument();

    await fireEvent.click(screen.getByRole("tab", { name: "Story generation params" }));
    expect(screen.getByLabelText(/number of words to include/i)).toBeInTheDocument();
  });

  it("saves the latest config after edits across tabs", async () => {
    window.__INITIAL_STATE__ = makeInitialState();
    render(App);

    await fireEvent.input(screen.getByLabelText("Model:"), {
      target: { value: "custom-model" },
    });

    await fireEvent.click(screen.getByRole("tab", { name: "Prompt" }));
    await fireEvent.input(screen.getByLabelText(/story language/i), {
      target: { value: "Spanish" },
    });

    await fireEvent.click(screen.getByRole("tab", { name: "Story generation params" }));
    await fireEvent.change(screen.getByLabelText(/card display mode/i), {
      target: { value: "detailed" },
    });

    await fireEvent.click(screen.getByRole("button", { name: "OK" }));

    const saveCall = pycmdMock.mock.calls
      .map(([command]) => command)
      .find((command): command is string => command.startsWith("settings_save:"));
    expect(saveCall).toBeDefined();

    const payload = JSON.parse(saveCall!.slice("settings_save:".length)) as InitialState["config"];
    expect(payload.llm.model).toBe("custom-model");
    expect(payload.target_language).toBe("Spanish");
    expect(payload.card_view_mode).toBe("detailed");
  });

  it("dispatches cancel and reset commands", async () => {
    window.__INITIAL_STATE__ = makeInitialState();
    render(App);

    await fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    await fireEvent.click(screen.getByRole("button", { name: "Reset All Settings" }));

    expect(pycmdMock).toHaveBeenCalledWith("settings_cancel");
    expect(pycmdMock).toHaveBeenCalledWith("settings_reset_defaults");
  });

  it("applies defaults-loaded callback data to the prompt tab", async () => {
    window.__INITIAL_STATE__ = makeInitialState();
    render(App);

    await fireEvent.click(screen.getByRole("tab", { name: "Prompt" }));

    window.onDefaultsLoaded?.({
      template: "Fresh {{ target_language }} template",
      variables: [{ name: "Mood", values: ["calm"], use_in_prompt: true }],
      card_fields: ["word", "definition"],
    });

    await waitFor(() => {
      expect(screen.getByLabelText(/story instructions/i)).toHaveValue(
        "Fresh {{ target_language }} template",
      );
    });
    expect(screen.getByText("Mood")).toBeInTheDocument();
    expect(screen.getByLabelText("definition")).toBeChecked();
    expect(screen.getByLabelText("sentence")).not.toBeChecked();
  });

  it("applies validation and preview callback results in the prompt tab", async () => {
    window.__INITIAL_STATE__ = makeInitialState();
    render(App);

    await fireEvent.click(screen.getByRole("tab", { name: "Prompt" }));
    await fireEvent.click(screen.getByRole("button", { name: "Preview" }));

    window.onPreviewResult?.({
      prompt_text: "Previewed prompt body",
      variable_choices: {},
      error: null,
    });
    window.onValidationResult?.({
      valid: false,
      message: "Template is broken",
      warnings: [],
    });
    window.onSaveError?.({ error: "save failed" });

    await waitFor(() => {
      expect(screen.getByText("Previewed prompt body")).toBeInTheDocument();
    });
    expect(screen.getByText("Template is broken")).toBeInTheDocument();
  });
});
