import { cleanup, fireEvent, render } from "@testing-library/svelte";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "../src/App.svelte";

afterEach(() => cleanup());

describe("App", () => {
  it("renders template from window.__INITIAL_STATE__ on mount", async () => {
    window.__INITIAL_STATE__ = {
      template: "{{ Genre }} adventure",
      variables: [{ name: "Genre", values: ["comedy"] }],
    };
    const { container } = render(App);
    await new Promise((r) => setTimeout(r, 10)); // let onMount run
    const textarea = container.querySelector("textarea");
    expect(textarea?.value).toBe("{{ Genre }} adventure");
  });

  it("calls pycmd prompt_save_state when template changes (debounced)", async () => {
    window.__INITIAL_STATE__ = { template: "initial", variables: [] };
    const { container } = render(App);
    await new Promise((r) => setTimeout(r, 10));

    const textarea = container.querySelector("textarea");
    await fireEvent.input(textarea, { target: { value: "new template" } });

    // Wait for debounce (300ms)
    await new Promise((r) => setTimeout(r, 400));
    const calls = global.pycmd.mock.calls;
    const saveCalls = calls.filter((c) => c[0].startsWith("prompt_save_state:"));
    expect(saveCalls.length).toBeGreaterThan(0);
    const payload = JSON.parse(saveCalls[saveCalls.length - 1][0].replace("prompt_save_state:", ""));
    expect(payload.template).toBe("new template");
  });

  it("onDefaultsLoaded updates template and variables", async () => {
    window.__INITIAL_STATE__ = { template: "old", variables: [] };
    const { container } = render(App);
    await new Promise((r) => setTimeout(r, 10));

    // Simulate Python calling window.onDefaultsLoaded
    window.onDefaultsLoaded({
      template: "Default {{ Genre }}",
      variables: [{ name: "Genre", values: ["drama"] }],
    });
    await new Promise((r) => setTimeout(r, 10));

    const textarea = container.querySelector("textarea");
    expect(textarea?.value).toBe("Default {{ Genre }}");
  });
});
