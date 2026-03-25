import { render, screen } from "@testing-library/svelte";
import CardControls from "../../src/components/CardControls.svelte";
import type { CardSelectionConfig } from "$lib/types.js";

const defaultConfig: CardSelectionConfig = {
  strategy: "most_fails",
  days_back: 0,
  suspended: "exclude",
  limit: 10,
  randomize_order: true,
};

describe("CardControls", () => {
  it("renders strategy select", () => {
    render(CardControls, {
      props: {
        config: defaultConfig,
        fsrsEnabled: false,
        limit: 10,
        viewMode: "compact" as const,
        cardCount: 5,
        onControlChanged: vi.fn(),
        onLimitChanged: vi.fn(),
        onViewModeToggle: vi.fn(),
      },
    });
    expect(screen.getByText("Strategy")).toBeInTheDocument();
  });

  it("shows card count and limit", () => {
    render(CardControls, {
      props: {
        config: defaultConfig,
        fsrsEnabled: false,
        limit: 15,
        viewMode: "compact" as const,
        cardCount: 8,
        onControlChanged: vi.fn(),
        onLimitChanged: vi.fn(),
        onViewModeToggle: vi.fn(),
      },
    });
    expect(screen.getByText("Cards: 8 (limit 15)")).toBeInTheDocument();
  });

  it("calls onLimitChanged when +5 clicked", () => {
    const onLimitChanged = vi.fn();
    render(CardControls, {
      props: {
        config: defaultConfig,
        fsrsEnabled: false,
        limit: 10,
        viewMode: "compact" as const,
        cardCount: 5,
        onControlChanged: vi.fn(),
        onLimitChanged,
        onViewModeToggle: vi.fn(),
      },
    });
    screen.getByText("+5").click();
    expect(onLimitChanged).toHaveBeenCalledWith(5);
  });

  it("calls onViewModeToggle when toggle button clicked", () => {
    const onViewModeToggle = vi.fn();
    render(CardControls, {
      props: {
        config: defaultConfig,
        fsrsEnabled: false,
        limit: 10,
        viewMode: "compact" as const,
        cardCount: 5,
        onControlChanged: vi.fn(),
        onLimitChanged: vi.fn(),
        onViewModeToggle,
      },
    });
    screen.getByText("Detailed view").click();
    expect(onViewModeToggle).toHaveBeenCalled();
  });

  it("shows 'Compact view' when in detailed mode", () => {
    render(CardControls, {
      props: {
        config: defaultConfig,
        fsrsEnabled: false,
        limit: 10,
        viewMode: "detailed" as const,
        cardCount: 5,
        onControlChanged: vi.fn(),
        onLimitChanged: vi.fn(),
        onViewModeToggle: vi.fn(),
      },
    });
    expect(screen.getByText("Compact view")).toBeInTheDocument();
  });
});
