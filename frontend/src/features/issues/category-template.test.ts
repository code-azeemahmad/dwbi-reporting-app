import { describe, expect, it } from "vitest";

import { fillFromTemplate, isTemplateText } from "./category-template";

describe("fillFromTemplate", () => {
  it("fills an empty field with the new category's text", () => {
    expect(fillFromTemplate("", null, "Area needs cleaning")).toBe(
      "Area needs cleaning",
    );
  });

  it("swaps untouched text from the previous category", () => {
    expect(
      fillFromTemplate(
        "Area needs cleaning",
        "Area needs cleaning",
        "Lights not working",
      ),
    ).toBe("Lights not working");
  });

  it("treats whitespace-only differences as untouched", () => {
    expect(
      fillFromTemplate(
        "  Area needs cleaning ",
        "Area needs cleaning",
        "X y z",
      ),
    ).toBe("X y z");
  });

  it("keeps text the reporter has written or edited", () => {
    expect(
      fillFromTemplate(
        "Area needs cleaning in N4",
        "Area needs cleaning",
        "Lights not working",
      ),
    ).toBe("Area needs cleaning in N4");
    expect(fillFromTemplate("My own title", null, "Lights not working")).toBe(
      "My own title",
    );
  });

  it("clears untouched template text when the new category has none", () => {
    expect(
      fillFromTemplate("Area needs cleaning", "Area needs cleaning", null),
    ).toBe("");
  });

  it("leaves an empty field empty when there is no template", () => {
    expect(fillFromTemplate("", null, null)).toBe("");
  });
});

describe("isTemplateText", () => {
  it("is true only for unchanged, non-empty template text", () => {
    expect(isTemplateText("Area needs cleaning", "Area needs cleaning")).toBe(
      true,
    );
    expect(isTemplateText("Area needs cleaning!", "Area needs cleaning")).toBe(
      false,
    );
    expect(isTemplateText("", null)).toBe(false);
  });
});
