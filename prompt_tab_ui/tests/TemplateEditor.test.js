import { cleanup, fireEvent, render } from "@testing-library/svelte";
import { afterEach, describe, expect, it, vi } from "vitest";
import TemplateEditor from "../src/TemplateEditor.svelte";

afterEach(() => cleanup());

describe("TemplateEditor", () => {
  it("Validate button sends pycmd prompt_validate", async () => {
    const { getByText } = render(TemplateEditor, {
      props: { template: "{{ Genre }}", variables: [] },
    });
    await fireEvent.click(getByText("Validate"));
    const call = global.pycmd.mock.calls[0][0];
    expect(call).toMatch(/^prompt_validate:/);
    const payload = JSON.parse(call.replace("prompt_validate:", ""));
    expect(payload.template).toBe("{{ Genre }}");
  });

  it("onValidationResult valid=true clears status area", async () => {
    const { container } = render(TemplateEditor, {
      props: {
        template: "t",
        variables: [],
        validationResult: { valid: true, warnings: [] },
      },
    });
    const status = container.querySelector(".status");
    expect(status?.textContent).toContain("valid");
    expect(status?.style.color).toBe("green");
  });

  it("onValidationResult valid=false shows error in status", async () => {
    const { container } = render(TemplateEditor, {
      props: {
        template: "t",
        variables: [],
        validationResult: { valid: false, message: "Syntax error at line 1" },
      },
    });
    const status = container.querySelector(".status");
    expect(status?.textContent).toContain("Syntax error");
    expect(status?.style.color).toBe("red");
  });

  it("onValidationResult with warnings shows warning in status", async () => {
    const { container } = render(TemplateEditor, {
      props: {
        template: "t",
        variables: [],
        validationResult: { valid: true, warnings: ["'Foo' is undefined"] },
      },
    });
    const status = container.querySelector(".status");
    expect(status?.textContent).toContain("Foo");
    expect(status?.style.color).toBe("orange");
  });

  it("Preview button sends pycmd prompt_preview", async () => {
    const { getByText } = render(TemplateEditor, {
      props: { template: "{{ Genre }}", variables: [{ name: "Genre", values: ["comedy"] }] },
    });
    await fireEvent.click(getByText("Preview"));
    const call = global.pycmd.mock.calls[0][0];
    expect(call).toMatch(/^prompt_preview:/);
    const payload = JSON.parse(call.replace("prompt_preview:", ""));
    expect(payload.template).toBe("{{ Genre }}");
    expect(payload.variables[0].name).toBe("Genre");
  });

  it("onPreviewResult makes PreviewPanel visible with rendered text", async () => {
    const { container, getByText } = render(TemplateEditor, {
      props: {
        template: "{{ Genre }} story",
        variables: [],
        previewResult: {
          prompt_text: "comedy story",
          variable_choices: { Genre: "comedy" },
        },
      },
    });
    // Click preview to show the panel
    await fireEvent.click(getByText("Preview"));
    expect(container.querySelector(".preview-panel")).toBeInTheDocument();
  });

  it("Reset All button sends pycmd prompt_reset_defaults", async () => {
    const { getByText } = render(TemplateEditor, {
      props: { template: "t", variables: [] },
    });
    await fireEvent.click(getByText("Reset All"));
    expect(global.pycmd).toHaveBeenCalledWith("prompt_reset_defaults");
  });
});
