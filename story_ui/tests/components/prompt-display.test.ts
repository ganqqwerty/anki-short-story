import { render, screen } from "@testing-library/svelte";
import PromptDisplay from "../../src/components/PromptDisplay.svelte";

describe("PromptDisplay", () => {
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
});
