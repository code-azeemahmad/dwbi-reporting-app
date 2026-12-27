import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { WorkflowPipeline } from "@/features/dashboard/workflow-pipeline";
import { formatMonth } from "@/lib/labels";

import { DescriptionList } from "./description-list";
import { SectionCard } from "./section-card";
import { StatCard } from "./stat-card";

describe("SectionCard", () => {
  it("is a region named by its heading, with an optional action", () => {
    render(
      <SectionCard title="Recent issues" action={<button>View all</button>}>
        <p>Body</p>
      </SectionCard>,
    );
    const region = screen.getByRole("region", { name: "Recent issues" });
    expect(within(region).getByText("Body")).toBeTruthy();
    expect(
      within(region).getByRole("button", { name: "View all" }),
    ).toBeTruthy();
  });

  it("keeps the step number out of the accessible name", () => {
    render(
      <SectionCard step={2} title="Where is it?">
        <p>Fields</p>
      </SectionCard>,
    );
    expect(screen.getByRole("heading", { name: "Where is it?" })).toBeTruthy();
  });
});

describe("DescriptionList", () => {
  it("pairs each label with its value", () => {
    render(
      <DescriptionList
        items={[
          { label: "Category", value: "Plumbing" },
          { label: "Location", value: "Department-wide" },
        ]}
      />,
    );
    expect(screen.getByText("Category").tagName).toBe("DT");
    expect(screen.getByText("Plumbing").tagName).toBe("DD");
  });
});

describe("StatCard", () => {
  it("links to its filtered list", () => {
    render(<StatCard label="Delayed" value={3} href="/issues?delayed=true" />);
    expect(
      screen.getByRole("link", { name: /3\s*Delayed/ }).getAttribute("href"),
    ).toBe("/issues?delayed=true");
  });

  it("is plain text without a link target", () => {
    render(<StatCard label="Users" value={12} />);
    expect(screen.queryByRole("link")).toBeNull();
    expect(screen.getByText("12")).toBeTruthy();
  });

  it("mutes a zero value so empty queues look calm", () => {
    render(<StatCard label="Critical" value={0} tone="danger" />);
    expect(screen.getByText("0").className).toContain("text-muted-foreground");
  });
});

describe("WorkflowPipeline", () => {
  it("renders the steps in order as links to their lists", () => {
    render(
      <WorkflowPipeline
        steps={[
          {
            label: "New",
            hint: "Waiting",
            value: 2,
            href: "/issues?status=submitted",
          },
          {
            label: "Approved",
            hint: "Ready to start",
            value: 0,
            href: "/issues?status=approved",
          },
        ]}
      />,
    );
    const links = screen.getAllByRole("link");
    expect(links.map((l) => l.getAttribute("href"))).toEqual([
      "/issues?status=submitted",
      "/issues?status=approved",
    ]);
    expect(links[0].textContent).toContain("New");
  });
});

describe("formatMonth", () => {
  it("turns an API month into a readable label", () => {
    expect(formatMonth("2026-12")).toMatch(/Dec.*2026/);
  });

  it("leaves unexpected input unchanged", () => {
    expect(formatMonth("not-a-month")).toBe("not-a-month");
  });
});
