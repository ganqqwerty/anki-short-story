import { cleanup, fireEvent, render } from "@testing-library/svelte";
import { afterEach, describe, expect, it, vi } from "vitest";
import VariablesEditor from "../src/VariablesEditor.svelte";

afterEach(() => cleanup());

const makeVars = (names) => names.map((name) => ({ name, values: ["x"] }));

describe("VariablesEditor", () => {
  it("Add: appends new entry and calls onChange", async () => {
    const onChange = vi.fn();
    const { getByText } = render(VariablesEditor, {
      props: { variables: makeVars(["Genre"]), templateText: "", onChange },
    });
    await fireEvent.click(getByText(/\+ Add Variable/));
    expect(onChange).toHaveBeenCalled();
    const newVars = onChange.mock.calls[0][0];
    expect(newVars.length).toBe(2);
    expect(newVars[1].name).toBe("New Variable");
  });

  it("Add: disabled when variables.length >= 100", () => {
    const vars = makeVars(Array.from({ length: 100 }, (_, i) => `V${i}`));
    const { getByText } = render(VariablesEditor, {
      props: { variables: vars, templateText: "", onChange: vi.fn() },
    });
    expect(getByText(/\+ Add Variable/).disabled).toBe(true);
  });

  it("Select: updates selectedIndex without calling onChange", async () => {
    const onChange = vi.fn();
    const { container } = render(VariablesEditor, {
      props: { variables: makeVars(["Genre", "Mood"]), templateText: "", onChange },
    });
    const chips = container.querySelectorAll(".chip");
    await fireEvent.click(chips[1]);
    expect(onChange).not.toHaveBeenCalled();
    // After selection, right panel should show the variable name
    expect(container.textContent).toContain("Mood");
  });

  it("Delete with name not in template removes entry and calls onChange", async () => {
    const onChange = vi.fn();
    const { container, queryByText } = render(VariablesEditor, {
      props: {
        variables: makeVars(["Genre", "Mood"]),
        templateText: "some template without variables",
        onChange,
      },
    });
    const chips = container.querySelectorAll(".chip");
    await fireEvent.contextMenu(chips[0]);
    const deleteBtn = container.querySelector('.context-menu button:last-child');
    await fireEvent.click(deleteBtn);
    expect(onChange).toHaveBeenCalled();
    const newVars = onChange.mock.calls[0][0];
    expect(newVars.length).toBe(1);
    expect(newVars[0].name).toBe("Mood");
  });

  it("Delete with name referenced in template shows confirmation", async () => {
    const onChange = vi.fn();
    const { container, getByText } = render(VariablesEditor, {
      props: {
        variables: makeVars(["Genre"]),
        templateText: "{{ Genre }} story",
        onChange,
      },
    });
    const chip = container.querySelector(".chip");
    await fireEvent.contextMenu(chip);
    const deleteBtn = container.querySelector('.context-menu button:last-child');
    await fireEvent.click(deleteBtn);
    // Confirmation dialog should appear
    expect(getByText(/delete it anyway/i)).toBeInTheDocument();
    // onChange not called yet
    expect(onChange).not.toHaveBeenCalled();
  });

  it("Delete with confirmation: on confirm calls onChange, on cancel does nothing", async () => {
    const onChange = vi.fn();
    const { container, getByText } = render(VariablesEditor, {
      props: {
        variables: makeVars(["Genre"]),
        templateText: "{{ Genre }} story",
        onChange,
      },
    });
    const chip = container.querySelector(".chip");
    await fireEvent.contextMenu(chip);
    const deleteBtn = container.querySelector('.context-menu button:last-child');
    await fireEvent.click(deleteBtn);
    // Cancel
    await fireEvent.click(getByText("Cancel"));
    expect(onChange).not.toHaveBeenCalled();

    // Show dialog again and confirm
    await fireEvent.contextMenu(chip);
    const deleteBtn2 = container.querySelector('.context-menu button:last-child');
    await fireEvent.click(deleteBtn2);
    await fireEvent.click(getByText("Delete"));
    expect(onChange).toHaveBeenCalled();
  });
});
