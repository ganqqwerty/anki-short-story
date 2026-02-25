/**
 * Tests for src/components/async-status.svelte
 *
 * Written BEFORE implementation (test-first).
 * Covers: idle renders nothing, pending with/without progress, done, error.
 */

import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/svelte";
import AsyncStatus from "../../src/components/async-status.svelte";

describe("AsyncStatus", () => {
  it("idle renders nothing visible (no text, no role)", () => {
    const { container } = render(AsyncStatus, { status: "idle" });
    // No text content should be visible
    expect(container.textContent?.trim()).toBe("");
  });

  it("pending shows message text", () => {
    render(AsyncStatus, {
      status: "pending",
      message: "Connecting…",
      progress: 0,
    });
    expect(screen.getByText(/Connecting…/)).toBeInTheDocument();
  });

  it("pending with progress > 0 shows percentage", () => {
    render(AsyncStatus, {
      status: "pending",
      message: "Loading…",
      progress: 50,
    });
    expect(screen.getByText(/50%/)).toBeInTheDocument();
  });

  it("done shows result text", () => {
    render(AsyncStatus, {
      status: "done",
      result: "Hello from GPT!",
    });
    expect(screen.getByText(/Hello from GPT!/)).toBeInTheDocument();
  });

  it("error shows error text", () => {
    render(AsyncStatus, {
      status: "error",
      error: "API key invalid",
    });
    expect(screen.getByText(/API key invalid/)).toBeInTheDocument();
  });
});
