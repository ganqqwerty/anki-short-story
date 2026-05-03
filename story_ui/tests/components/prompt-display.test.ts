import { fireEvent, render, screen, waitFor } from "@testing-library/svelte";
import PromptDisplay from "../../src/components/PromptDisplay.svelte";

const { loggerErrorMock } = vi.hoisted(() => ({
  loggerErrorMock: vi.fn(),
}));

vi.mock("$lib/logger.js", () => ({
  logger: {
    error: loggerErrorMock,
  },
}));

describe("PromptDisplay", () => {
  beforeEach(() => {
    loggerErrorMock.mockReset();
    vi.useRealTimers();
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText: vi.fn().mockResolvedValue(undefined) },
    });
  });

  it("displays prompt text in textarea", () => {
    render(PromptDisplay, {
      props: { prompt: "Hello World Prompt", isLoading: false },
    });
    expect(screen.getByDisplayValue("Hello World Prompt")).toBeInTheDocument();
  });

  it("shows copy button", () => {
    render(PromptDisplay, {
      props: { prompt: "test", isLoading: false },
    });
    expect(screen.getByText("Copy Prompt to Clipboard")).toBeInTheDocument();
  });

  it("disables copy button when loading", () => {
    render(PromptDisplay, {
      props: { prompt: "test", isLoading: true },
    });
    const btn = screen.getByText("Copy Prompt to Clipboard") as HTMLButtonElement;
    expect(btn.disabled).toBe(true);
  });

  it("shows loading state", () => {
    render(PromptDisplay, {
      props: { prompt: "test", isLoading: true },
    });
    expect(screen.getByText("Regenerating prompt...")).toBeInTheDocument();
  });

  it("disables copy button when prompt is empty", () => {
    render(PromptDisplay, {
      props: { prompt: "", isLoading: false },
    });
    const btn = screen.getByText("Copy Prompt to Clipboard") as HTMLButtonElement;
    expect(btn.disabled).toBe(true);
  });

  it("copies with navigator.clipboard and resets the copied label", async () => {
    vi.useFakeTimers();
    const writeTextMock = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText: writeTextMock },
    });

    render(PromptDisplay, {
      props: { prompt: "copy me", isLoading: false },
    });

    await fireEvent.click(screen.getByRole("button", { name: "Copy Prompt to Clipboard" }));

    expect(writeTextMock).toHaveBeenCalledWith("copy me");
    expect(screen.getByRole("button", { name: "Copied!" })).toBeInTheDocument();

    vi.advanceTimersByTime(2000);

    await waitFor(() => {
      expect(
        screen.getByRole("button", { name: "Copy Prompt to Clipboard" }),
      ).toBeInTheDocument();
    });
  });

  it("falls back to execCommand when navigator.clipboard is unavailable", async () => {
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: undefined,
    });
    const execCommandMock = vi.fn(() => true);
    Object.defineProperty(document, "execCommand", {
      configurable: true,
      value: execCommandMock,
    });

    render(PromptDisplay, {
      props: { prompt: "legacy copy", isLoading: false },
    });

    await fireEvent.click(screen.getByRole("button", { name: "Copy Prompt to Clipboard" }));

    expect(execCommandMock).toHaveBeenCalledWith("copy");
    expect(screen.getByRole("button", { name: "Copied!" })).toBeInTheDocument();
  });

  it("logs an error when clipboard copy fails", async () => {
    const failure = new Error("copy failed");
    Object.defineProperty(navigator, "clipboard", {
      configurable: true,
      value: { writeText: vi.fn().mockRejectedValue(failure) },
    });

    render(PromptDisplay, {
      props: { prompt: "copy me", isLoading: false },
    });

    await fireEvent.click(screen.getByRole("button", { name: "Copy Prompt to Clipboard" }));

    await waitFor(() => {
      expect(loggerErrorMock).toHaveBeenCalledWith("Copy to clipboard failed", failure);
    });
  });
});
