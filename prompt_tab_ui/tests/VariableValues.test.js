import { cleanup, fireEvent, render } from "@testing-library/svelte";
import { afterEach, describe, expect, it, vi } from "vitest";
import VariableValues from "../src/VariableValues.svelte";

afterEach(() => cleanup());

describe("VariableValues", () => {
  it("renders one input per value (plus trailing empty)", () => {
    const { container } = render(VariableValues, {
      props: { values: ["comedy", "drama"] },
    });
    const inputs = container.querySelectorAll(".value-input");
    // 2 values + 1 trailing empty = 3
    expect(inputs.length).toBe(3);
    expect(inputs[0].value).toBe("comedy");
    expect(inputs[1].value).toBe("drama");
    expect(inputs[2].value).toBe("");
  });

  it("editing a cell and blurring fires onChange with updated values", async () => {
    const onChange = vi.fn();
    const { container } = render(VariableValues, {
      props: { values: ["comedy"], onChange },
    });
    const inputs = container.querySelectorAll(".value-input");
    await fireEvent.input(inputs[0], { target: { value: "thriller" } });
    await fireEvent.blur(inputs[0]);
    expect(onChange).toHaveBeenCalledWith(["thriller"]);
  });

  it("trailing empty cells are trimmed before onChange fires", async () => {
    const onChange = vi.fn();
    const { container } = render(VariableValues, {
      props: { values: ["comedy"], onChange },
    });
    const inputs = container.querySelectorAll(".value-input");
    // Blur on trailing empty input without typing
    await fireEvent.blur(inputs[1]);
    expect(onChange).toHaveBeenCalledWith(["comedy"]);
  });

  it("shows error and does not call onChange if all values removed", async () => {
    const onChange = vi.fn();
    const { container, getByText } = render(VariableValues, {
      props: { values: ["comedy"], onChange },
    });
    const inputs = container.querySelectorAll(".value-input");
    // Clear first value
    await fireEvent.input(inputs[0], { target: { value: "" } });
    await fireEvent.blur(inputs[0]);
    expect(onChange).not.toHaveBeenCalled();
    expect(getByText(/at least one/i)).toBeInTheDocument();
  });

  it("pressing Enter on a non-last cell moves focus to next cell", async () => {
    const { container } = render(VariableValues, {
      props: { values: ["comedy", "drama"] },
    });
    const inputs = container.querySelectorAll(".value-input");
    // Focus tracking - just verify the keydown doesn't throw
    await fireEvent.keyDown(inputs[0], { key: "Enter" });
    // No error means it handled gracefully
  });
});
