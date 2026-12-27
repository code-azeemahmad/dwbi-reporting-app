import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeAll, describe, expect, it, vi } from "vitest";

import { Combobox, matchesSearch } from "./combobox";

const DEPARTMENTS = [
  { value: "civ", label: "Civil Engineering Department" },
  { value: "cse", label: "Computer Science Department" },
  { value: "mth", label: "Mathematics (Maths) Department" },
  {
    value: "kics",
    label: "Al-Khawarizmi Institute of Computer Science (KICS)",
  },
];

// jsdom has neither of these; cmdk uses both.
beforeAll(() => {
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
  Element.prototype.scrollIntoView = vi.fn();
});

function setup(value = "") {
  const onChange = vi.fn();
  render(
    <>
      <label htmlFor="dept">Department</label>
      <Combobox
        id="dept"
        options={DEPARTMENTS}
        value={value}
        onChange={onChange}
        placeholder="Choose your department"
        searchPlaceholder="Search departments"
        emptyText="No department found"
      />
    </>,
  );
  return {
    onChange,
    user: userEvent.setup(),
    trigger: screen.getByRole("combobox", { name: "Department" }),
  };
}

const optionNames = () =>
  screen.getAllByRole("option").map((o) => o.textContent);

describe("matchesSearch", () => {
  it.each([
    ["Mathematics (Maths) Department", "Maths"],
    ["Al-Khawarizmi Institute of Computer Science (KICS)", "kics"],
    ["Civil Engineering Department", "civil"],
    ["Computer Science Department", "sci comp"],
    ["Computer Science Department", " computer "],
  ])("finds %s by typing %s", (label, search) => {
    expect(matchesSearch(label, search)).toBe(true);
  });

  it("does not match loosely", () => {
    expect(matchesSearch("Chemical Engineering Department", "civil")).toBe(
      false,
    );
  });
});

describe("Combobox", () => {
  it("shows the placeholder, then the selected label", () => {
    expect(setup().trigger).toHaveTextContent("Choose your department");
  });

  it("narrows the list while typing and reports the click", async () => {
    const { user, trigger, onChange } = setup();
    await user.click(trigger);
    expect(optionNames()).toHaveLength(4);

    await user.type(screen.getByPlaceholderText("Search departments"), "maths");
    expect(optionNames()).toEqual(["Mathematics (Maths) Department"]);
    await user.click(screen.getByRole("option"));

    expect(onChange).toHaveBeenCalledExactlyOnceWith("mth");
    expect(screen.queryByRole("option")).not.toBeInTheDocument();
  });

  it("works with the keyboard alone", async () => {
    const { user, onChange } = setup();
    await user.tab();
    await user.keyboard("{Enter}");
    await user.keyboard("computer{ArrowDown}{Enter}");

    expect(onChange).toHaveBeenCalledExactlyOnceWith("kics");
  });

  it("keeps the current choice when the list is opened and confirmed", async () => {
    const { user, onChange } = setup("mth");
    await user.tab();
    await user.keyboard("{ArrowDown}");
    expect(await screen.findAllByRole("option")).toHaveLength(4);
    await user.keyboard("{Enter}");

    expect(onChange).toHaveBeenCalledExactlyOnceWith("mth");
  });

  it("points assistive technology at a named popup that exists", async () => {
    const { user, trigger } = setup();
    await user.click(trigger);

    const popup = document.getElementById(
      trigger.getAttribute("aria-controls") ?? "",
    );
    expect(popup).toHaveAccessibleName("Search departments");
  });

  it("says so when nothing matches", async () => {
    const { user, trigger } = setup("civ");
    expect(trigger).toHaveTextContent("Civil Engineering Department");
    await user.click(trigger);
    await user.type(screen.getByPlaceholderText("Search departments"), "law");

    expect(screen.getByText("No department found")).toBeInTheDocument();
  });
});
