import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { IssueListItem } from "@/types/api";

import { IssueTable } from "./issue-table";

const issue: IssueListItem = {
  id: "i1",
  issue_number: "CSE-2026-00001",
  title: "Projector broken",
  status: "in_progress",
  priority: "critical",
  department_code: "CSE",
  category_name: "Infrastructure",
  location: "CSE Building · First Floor · Room 101",
  reporter_name: "Dr. A",
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
  is_delayed: true,
};

describe("IssueTable", () => {
  it("shows status, priority and delay as text, not colour alone", () => {
    render(<IssueTable issues={[issue]} />);

    expect(
      screen.getAllByRole("link", { name: "Projector broken" })[0],
    ).toHaveAttribute("href", "/issues/i1");
    expect(screen.getAllByText("In progress").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Critical").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Delayed").length).toBeGreaterThan(0);
  });

  it("shows who reported it next to when, without a separate column", () => {
    render(<IssueTable issues={[issue]} />);

    expect(
      screen.queryByRole("columnheader", { name: "Reporter" }),
    ).not.toBeInTheDocument();
    expect(screen.getByText("by Dr. A")).toBeInTheDocument();
  });

  it("can hide the reporter column", () => {
    render(<IssueTable issues={[issue]} showReporter={false} />);

    expect(screen.queryByText("Dr. A")).not.toBeInTheDocument();
  });
});
