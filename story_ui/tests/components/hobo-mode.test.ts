import { render, screen, waitFor } from "@testing-library/svelte";
import HoboMode from "../../src/components/HoboMode.svelte";
import type { HoboState } from "$lib/types.js";

const { startAsyncOpMock, loggerErrorMock } = vi.hoisted(() => ({
  startAsyncOpMock: vi.fn(),
  loggerErrorMock: vi.fn(),
}));

vi.mock("$lib/async-jobs.js", () => ({
  startAsyncOp: startAsyncOpMock,
}));

vi.mock("$lib/logger.js", () => ({
  logger: {
    error: loggerErrorMock,
  },
}));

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
  beforeEach(() => {
    startAsyncOpMock.mockReset();
    loggerErrorMock.mockReset();
  });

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

  it("regenerates the prompt and updates provider links", async () => {
    startAsyncOpMock.mockResolvedValue({
      prompt: "Regenerated prompt",
      provider_urls: [
        {
          name: "Gemini",
          url: "https://gemini.google.com",
          supports_prefill: true,
          prefilled_url: "https://gemini.google.com/app?q=Regenerated",
        },
      ],
      prompt_too_long: false,
      prompt_length: 18,
    });

    const { component } = render(HoboMode, {
      props: {
        hoboState: makeHoboState(),
        getVisibleCardIds: () => [7, 9],
      },
    });

    await component.regeneratePrompt();

    expect(startAsyncOpMock).toHaveBeenCalledWith(
      "regenerate_hobo_prompt",
      { card_ids: [7, 9] },
    );
    expect(screen.getByDisplayValue("Regenerated prompt")).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByRole("link", { name: "Gemini" })).toHaveAttribute(
        "href",
        "https://gemini.google.com/app?q=Regenerated",
      );
    });
  });

  it("shows an empty-card fallback without calling the backend", async () => {
    const { component } = render(HoboMode, {
      props: {
        hoboState: makeHoboState(),
        getVisibleCardIds: () => [],
      },
    });

    await component.regeneratePrompt();

    expect(startAsyncOpMock).not.toHaveBeenCalled();
    expect(
      screen.getByDisplayValue("No cards available. Adjust your filters to include more cards."),
    ).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "ChatGPT" })).not.toBeInTheDocument();
  });

  it("shows an error fallback when regeneration fails", async () => {
    const failure = new Error("boom");
    startAsyncOpMock.mockRejectedValue(failure);

    const { component } = render(HoboMode, {
      props: {
        hoboState: makeHoboState(),
        getVisibleCardIds: () => [3],
      },
    });

    await component.regeneratePrompt();

    expect(loggerErrorMock).toHaveBeenCalledWith(
      "Failed to regenerate hobo prompt",
      failure,
    );
    expect(
      screen.getByDisplayValue("Error regenerating prompt. Please try again."),
    ).toBeInTheDocument();
  });
});
