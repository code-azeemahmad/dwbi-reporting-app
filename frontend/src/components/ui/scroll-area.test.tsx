import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ScrollArea } from "./scroll-area";

/** jsdom has no layout, so the sizes are given. */
function measure(el: HTMLElement, scrollWidth: number, clientWidth: number) {
  Object.defineProperty(el, "scrollWidth", { value: scrollWidth });
  Object.defineProperty(el, "clientWidth", { value: clientWidth });
}

function renderArea(scrollWidth: number, clientWidth: number) {
  render(<ScrollArea data-testid="area">wide</ScrollArea>);
  const area = screen.getByTestId("area");
  measure(area, scrollWidth, clientWidth);
  fireEvent.scroll(area);
  return area;
}

describe("ScrollArea", () => {
  it("shows that there is more to the right", () => {
    renderArea(900, 300);
    expect(screen.getByTestId("more-right")).toBeInTheDocument();
    expect(screen.queryByTestId("more-left")).not.toBeInTheDocument();
  });

  it("swaps the hint at the end of the scroll", () => {
    const area = renderArea(900, 300);
    area.scrollLeft = 600;
    fireEvent.scroll(area);
    expect(screen.queryByTestId("more-right")).not.toBeInTheDocument();
    expect(screen.getByTestId("more-left")).toBeInTheDocument();
  });

  it("shows no hint when everything fits", () => {
    renderArea(300, 300);
    expect(screen.queryByTestId("more-right")).not.toBeInTheDocument();
    expect(screen.queryByTestId("more-left")).not.toBeInTheDocument();
  });

  it("can leave out the left shadow", () => {
    render(
      <ScrollArea data-testid="area" leftShadow={false}>
        wide
      </ScrollArea>,
    );
    const area = screen.getByTestId("area");
    measure(area, 900, 300);
    area.scrollLeft = 300;
    fireEvent.scroll(area);
    expect(screen.getByTestId("more-right")).toBeInTheDocument();
    expect(screen.queryByTestId("more-left")).not.toBeInTheDocument();
  });
});
