import { render, screen } from "@testing-library/svelte";
import HoboMode from "../../src/components/HoboMode.svelte";
import type { HoboState } from "$lib/types.js";

const makeHoboState = (overrides?: Partial<HoboState>): HoboState => ({
  active: true,
  reason: "no_api_key",
  prompt: "Write a story using these words: Haus, Baum",
  provider_urls: [
    { name: "ChatGPT", url: "https://chat.openai.com", supports_prefill: true, prefilled_url: "https://chat.openai.com/?q=test" },
    { name: "Claude", url: "https://claude.ai", supports_prefill: true, prefilled_url: "https://claude.ai/new?q=test" },
  ],
  prompt_too_long: false,
  prompt_length: 50,
  video_url: "",
  ...overrides,
});

describe("HoboMode", () => {
  it("renders banner with reason", () => {
    render(HoboMode, {
      props: {
        hoboState: makeHoboState(),
        getVisibleCardIds: () => [1, 2],
      },
    });
    expect(screen.getByText("Hobo Mode")).toBeInTheDocument();
    expect(screen.getByText(/No API key configured/)).toBeInTheDocument();
  });

  it("renders prompt textarea", () => {
    render(HoboMode, {
      props: {
        hoboState: makeHoboState(),
        getVisibleCardIds: () => [1, 2],
      },
    });
    const textarea = screen.getByDisplayValue(/Write a story using these words/);
    expect(textarea).toBeInTheDocument();
  });

  it("renders provider links", () => {
    render(HoboMode, {
      props: {
        hoboState: makeHoboState(),
        getVisibleCardIds: () => [1, 2],
      },
    });
    expect(screen.getByText("ChatGPT")).toBeInTheDocument();
    expect(screen.getByText("Claude")).toBeInTheDocument();
  });

  it("renders copy button", () => {
    render(HoboMode, {
      props: {
        hoboState: makeHoboState(),
        getVisibleCardIds: () => [1, 2],
      },
    });
    expect(screen.getByText("Copy Prompt to Clipboard")).toBeInTheDocument();
  });

  it("shows forced-by-setting message when reason is not no_api_key", () => {
    render(HoboMode, {
      props: {
        hoboState: makeHoboState({ reason: "forced_by_setting" }),
        getVisibleCardIds: () => [1, 2],
      },
    });
    expect(screen.getByText(/Hobo Mode is enabled in settings/)).toBeInTheDocument();
  });

  it("shows prompt-too-long warning", () => {
    render(HoboMode, {
      props: {
        hoboState: makeHoboState({ prompt_too_long: true }),
        getVisibleCardIds: () => [1, 2],
      },
    });
    expect(screen.getByText(/too long for URL prefilling/)).toBeInTheDocument();
  });
});
