import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/svelte";
import VariableValues from "../../src/tabs/variable-values.svelte";

describe("VariableValues", () => {
  it("renders only committed rows plus the add button", () => {
    render(VariableValues, {
      values: ["happy", "sad"],
      onChange: vi.fn(),
    });

    expect(screen.getAllByRole("textbox")).toHaveLength(2);
    expect(screen.getByRole("button", { name: "Add Possible Value" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Delete value 1" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Delete value 2" })).toBeInTheDocument();
  });

  it("Add Possible Value appends a new row and focuses it", async () => {
    render(VariableValues, {
      values: ["happy"],
      onChange: vi.fn(),
    });

    await fireEvent.click(screen.getByRole("button", { name: "Add Possible Value" }));

    const inputs = screen.getAllByRole("textbox");
    expect(inputs).toHaveLength(2);
    expect(inputs[1]).toHaveFocus();
  });

  it("Enter commits edits without creating another row", async () => {
    const onChange = vi.fn();
    render(VariableValues, {
      values: ["happy"],
      onChange,
    });

    const input = screen.getByDisplayValue("happy");
    await fireEvent.input(input, { target: { value: "stormy" } });
    await fireEvent.keyDown(input, { key: "Enter" });

    expect(onChange).toHaveBeenCalledWith(["stormy"]);
    expect(screen.getAllByRole("textbox")).toHaveLength(1);
  });

  it("Delete removes the targeted committed row", async () => {
    const onChange = vi.fn();
    render(VariableValues, {
      values: ["happy", "sad"],
      onChange,
    });

    await fireEvent.click(screen.getByRole("button", { name: "Delete value 1" }));

    expect(onChange).toHaveBeenCalledWith(["sad"]);
    expect(screen.queryByDisplayValue("happy")).not.toBeInTheDocument();
    expect(screen.getByDisplayValue("sad")).toBeInTheDocument();
  });

  it("keeps the last committed row undeletable while blank drafts stay deletable", async () => {
    const onChange = vi.fn();
    render(VariableValues, {
      values: ["happy"],
      onChange,
    });

    expect(screen.getByRole("button", { name: "Delete value 1" })).toBeDisabled();

    await fireEvent.click(screen.getByRole("button", { name: "Add Possible Value" }));

    expect(screen.getByRole("button", { name: "Delete value 1" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Delete value 2" })).not.toBeDisabled();

    await fireEvent.click(screen.getByRole("button", { name: "Delete value 2" }));

    expect(onChange).not.toHaveBeenCalled();
    expect(screen.getAllByRole("textbox")).toHaveLength(1);
  });

  it("commit trims whitespace, drops blanks, preserves order, and accepts duplicates", async () => {
    const onChange = vi.fn();
    render(VariableValues, {
      values: ["alpha", "beta", "gamma"],
      onChange,
    });

    const inputs = screen.getAllByRole("textbox");
    await fireEvent.input(inputs[0]!, { target: { value: "  first  " } });
    await fireEvent.input(inputs[1]!, { target: { value: "   " } });
    await fireEvent.input(inputs[2]!, { target: { value: " first " } });
    await fireEvent.blur(inputs[2]!);

    expect(onChange).toHaveBeenCalledWith(["first", "first"]);
    expect(screen.getAllByRole("textbox")).toHaveLength(2);
  });

  it("blank-only commit shows the inline error and does not emit onChange", async () => {
    const onChange = vi.fn();
    render(VariableValues, {
      values: ["happy"],
      onChange,
    });

    const input = screen.getByDisplayValue("happy");
    await fireEvent.input(input, { target: { value: "   " } });
    await fireEvent.blur(input);

    expect(onChange).not.toHaveBeenCalled();
    expect(screen.getByText("At least one non-empty value is required.")).toBeInTheDocument();
  });

  it("prop resync after invalid state discards blank-only drafts", async () => {
    const onChange = vi.fn();
    const { rerender } = render(VariableValues, {
      values: ["happy"],
      onChange,
    });

    const input = screen.getByDisplayValue("happy");
    await fireEvent.input(input, { target: { value: "   " } });
    await fireEvent.blur(input);

    expect(screen.getByText("At least one non-empty value is required.")).toBeInTheDocument();

    await rerender({
      values: ["sad"],
      onChange,
    });

    expect(screen.queryByText("At least one non-empty value is required.")).not.toBeInTheDocument();
    expect(screen.getAllByRole("textbox")).toHaveLength(1);
    expect(screen.getByDisplayValue("sad")).toBeInTheDocument();
  });
});
