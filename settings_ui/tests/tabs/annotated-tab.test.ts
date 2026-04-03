/**
 * Tests for the annotated mode settings tab — Stage 2 acceptance criteria.
 *
 * Tests the AnnotatedTab component (to be created) which allows users
 * to configure annotated mode, target/translation languages, and tooltip trigger.
 *
 * All tests are expected to FAIL until Stage 2 implementation lands:
 * the AnnotatedTab component does not exist yet.
 */

import { describe, expect, it, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/svelte";
import { tick } from "svelte";
import AnnotatedTab from "../../src/tabs/annotated-tab.svelte";

// ---------------------------------------------------------------------------
// Fixtures
// ---------------------------------------------------------------------------

interface AnnotatedTabProps {
  annotatedMode: boolean;
  targetLanguage: string;
  translationLanguage: string;
  tooltipTrigger: "click" | "modifier_hover";
  providerSupportsStructuredOutput: boolean;
  onchange: (state: {
    annotatedMode: boolean;
    targetLanguage: string;
    translationLanguage: string;
    tooltipTrigger: "click" | "modifier_hover";
  }) => void;
}

function makeProps(overrides?: Partial<AnnotatedTabProps>): AnnotatedTabProps {
  return {
    annotatedMode: false,
    targetLanguage: "",
    translationLanguage: "",
    tooltipTrigger: "click",
    providerSupportsStructuredOutput: true,
    onchange: vi.fn(),
    ...overrides,
  };
}

// ---------------------------------------------------------------------------
// 3a. Annotated tab rendering
// ---------------------------------------------------------------------------

describe("AnnotatedTab — rendering", () => {
  it("renders annotated mode toggle", () => {
    render(AnnotatedTab, { props: makeProps() });
    const toggle = document.querySelector("[data-annotated-toggle]") as HTMLInputElement;
    expect(toggle).not.toBeNull();
    expect(toggle.type).toBe("checkbox");
  });

  it("renders target_language input", () => {
    render(AnnotatedTab, { props: makeProps() });
    const input = document.querySelector("[data-target-language]");
    expect(input).not.toBeNull();
  });

  it("renders translation_language input", () => {
    render(AnnotatedTab, { props: makeProps() });
    const input = document.querySelector("[data-translation-language]");
    expect(input).not.toBeNull();
  });

  it("renders tooltip_trigger selector", () => {
    render(AnnotatedTab, { props: makeProps() });
    const select = document.querySelector("[data-tooltip-trigger]") as HTMLSelectElement;
    expect(select).not.toBeNull();

    // Should have click and modifier_hover options
    const options = Array.from(select.querySelectorAll("option")).map(
      (o) => (o as HTMLOptionElement).value,
    );
    expect(options).toContain("click");
    expect(options).toContain("modifier_hover");
  });

  it("toggle emits config change", async () => {
    const onchange = vi.fn();
    render(AnnotatedTab, {
      props: makeProps({ onchange }),
    });

    const toggle = document.querySelector("[data-annotated-toggle]") as HTMLInputElement;
    expect(toggle).not.toBeNull();

    await fireEvent.click(toggle);

    expect(onchange).toHaveBeenCalled();
    const callArg = onchange.mock.calls[0]?.[0];
    expect(callArg.annotatedMode).toBe(true);
  });
});

// ---------------------------------------------------------------------------
// 3b. Provider gating
// ---------------------------------------------------------------------------

describe("AnnotatedTab — provider gating", () => {
  it("unsupported provider disables toggle", () => {
    render(AnnotatedTab, {
      props: makeProps({ providerSupportsStructuredOutput: false }),
    });

    const toggle = document.querySelector("[data-annotated-toggle]") as HTMLInputElement;
    expect(toggle).not.toBeNull();
    expect(toggle.disabled).toBe(true);

    // Notification should be visible
    const notification = document.querySelector("[data-provider-notification]");
    expect(notification).not.toBeNull();
    expect(notification!.textContent).toContain("structured-output");
  });

  it("supported provider enables toggle", () => {
    render(AnnotatedTab, {
      props: makeProps({ providerSupportsStructuredOutput: true }),
    });

    const toggle = document.querySelector("[data-annotated-toggle]") as HTMLInputElement;
    expect(toggle).not.toBeNull();
    expect(toggle.disabled).toBe(false);

    // No notification
    const notification = document.querySelector("[data-provider-notification]");
    expect(notification).toBeNull();
  });

  it("switching from supported to unsupported unchecks and disables", async () => {
    const onchange = vi.fn();
    const { rerender } = render(AnnotatedTab, {
      props: makeProps({
        annotatedMode: true,
        providerSupportsStructuredOutput: true,
        onchange,
      }),
    });

    // Initially enabled and checked
    let toggle = document.querySelector("[data-annotated-toggle]") as HTMLInputElement;
    expect(toggle.disabled).toBe(false);
    expect(toggle.checked).toBe(true);

    // Switch to unsupported provider
    await rerender({
      ...makeProps({
        annotatedMode: true,
        providerSupportsStructuredOutput: false,
        onchange,
      }),
    });
    await tick();

    toggle = document.querySelector("[data-annotated-toggle]") as HTMLInputElement;
    expect(toggle.disabled).toBe(true);

    // onchange should have been called to uncheck annotated mode
    const lastCall = onchange.mock.calls[onchange.mock.calls.length - 1]?.[0];
    expect(lastCall?.annotatedMode).toBe(false);
  });

  it("switching back to supported re-enables but stays off", async () => {
    const onchange = vi.fn();
    const { rerender } = render(AnnotatedTab, {
      props: makeProps({
        annotatedMode: false,
        providerSupportsStructuredOutput: false,
        onchange,
      }),
    });

    // Initially disabled
    let toggle = document.querySelector("[data-annotated-toggle]") as HTMLInputElement;
    expect(toggle.disabled).toBe(true);

    // Switch back to supported
    await rerender({
      ...makeProps({
        annotatedMode: false,
        providerSupportsStructuredOutput: true,
        onchange,
      }),
    });
    await tick();

    toggle = document.querySelector("[data-annotated-toggle]") as HTMLInputElement;
    expect(toggle.disabled).toBe(false);
    expect(toggle.checked).toBe(false);
  });

  it("syncs text inputs from updated parent props", async () => {
    const { rerender } = render(AnnotatedTab, {
      props: makeProps({
        targetLanguage: "",
        translationLanguage: "",
      }),
    });

    await rerender(
      makeProps({
        targetLanguage: "German",
        translationLanguage: "English",
      }),
    );
    await tick();

    const target = document.querySelector("[data-target-language]") as HTMLInputElement;
    const translation = document.querySelector("[data-translation-language]") as HTMLInputElement;
    expect(target.value).toBe("German");
    expect(translation.value).toBe("English");
  });
});
