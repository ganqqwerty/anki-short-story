import { cleanup, fireEvent, render } from "@testing-library/svelte";
import { afterEach, describe, expect, it, vi } from "vitest";
import VariableList from "../src/VariableList.svelte";

afterEach(() => cleanup());

const makeVars = (names) => names.map((name) => ({ name, values: ["x"] }));

describe("VariableList", () => {
  it("renders all variable names as chips", () => {
    const { getByText } = render(VariableList, {
      props: { variables: makeVars(["Genre", "Mood"]) },
    });
    expect(getByText("Genre")).toBeInTheDocument();
    expect(getByText("Mood")).toBeInTheDocument();
  });

  it("highlights the selected index", () => {
    const { container } = render(VariableList, {
      props: { variables: makeVars(["Genre", "Mood"]), selectedIndex: 0 },
    });
    const chips = container.querySelectorAll(".chip");
    expect(chips[0].classList.contains("selected")).toBe(true);
    expect(chips[1].classList.contains("selected")).toBe(false);
  });

  it("single click fires onSelect with correct index", async () => {
    const onSelect = vi.fn();
    const { container } = render(VariableList, {
      props: { variables: makeVars(["Genre", "Mood"]), onSelect },
    });
    const chips = container.querySelectorAll(".chip");
    await fireEvent.click(chips[1]);
    expect(onSelect).toHaveBeenCalledWith(1);
  });

  it("Add button fires onAdd", async () => {
    const onAdd = vi.fn();
    const { getByText } = render(VariableList, {
      props: { variables: makeVars(["Genre"]), onAdd },
    });
    await fireEvent.click(getByText(/\+ Add Variable/));
    expect(onAdd).toHaveBeenCalled();
  });

  it("Add button is disabled when at max count", () => {
    const vars = makeVars(Array.from({ length: 3 }, (_, i) => `V${i}`));
    const { getByText } = render(VariableList, {
      props: { variables: vars, maxCount: 3 },
    });
    expect(getByText(/\+ Add Variable/).disabled).toBe(true);
  });

  it("right-click shows context menu with Rename and Delete", async () => {
    const { container, getByText } = render(VariableList, {
      props: { variables: makeVars(["Genre"]) },
    });
    const chip = container.querySelector(".chip");
    await fireEvent.contextMenu(chip);
    expect(getByText("Rename")).toBeInTheDocument();
    expect(getByText("Delete")).toBeInTheDocument();
  });

  it("Delete in context menu fires onDelete with correct index", async () => {
    const onDelete = vi.fn();
    const { container, getByText } = render(VariableList, {
      props: { variables: makeVars(["Genre", "Mood"]), onDelete },
    });
    const chips = container.querySelectorAll(".chip");
    await fireEvent.contextMenu(chips[1]);
    await fireEvent.click(getByText("Delete"));
    expect(onDelete).toHaveBeenCalledWith(1);
  });
});
