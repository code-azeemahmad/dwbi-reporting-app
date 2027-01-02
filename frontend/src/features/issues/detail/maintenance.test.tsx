import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "@/lib/api-client";
import type { IssueDetail, IssuePermissions } from "@/types/api";

import { Comments, visibilityOptions } from "./comments";
import { MaintenanceCard } from "./maintenance-card";
import { WorkflowActions } from "./workflow-actions";
import { parseWorkers } from "./worker-count";

const push = vi.hoisted(() => vi.fn());
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));

const permissions: IssuePermissions = {
  allowed_transitions: [],
  can_edit: false,
  can_comment: true,
  can_comment_internal: false,
  can_comment_maintenance: false,
  can_add_images: false,
  can_remove_any_image: false,
  can_add_documents: false,
  can_set_priority: false,
  can_assign: false,
  can_update_workers: false,
};
const officer = { id: "o1", full_name: "Officer One" };

function issue(
  extra: Partial<IssueDetail>,
  allowed: Partial<IssuePermissions> = {},
): IssueDetail {
  return {
    id: "i1",
    issue_number: "CSE-2027-00001",
    status: "approved",
    assignment: null,
    ...extra,
    permissions: { ...permissions, ...allowed },
  } as IssueDetail;
}

function show(ui: React.ReactNode) {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  render(<QueryClientProvider client={client}>{ui}</QueryClientProvider>);
  return userEvent.setup();
}

const button = (name: string) => screen.getByRole("button", { name });

beforeEach(() => vi.restoreAllMocks());

describe("sending an issue to maintenance", () => {
  const approved = issue(
    {},
    { allowed_transitions: ["assigned", "in_progress"], can_assign: true },
  );

  it("sends it to the chosen officer with instructions", async () => {
    vi.spyOn(api, "get").mockResolvedValue([
      { ...officer, open_jobs: 2 },
      { id: "o2", full_name: "Officer Two", open_jobs: 1 },
    ]);
    const post = vi.spyOn(api, "post").mockResolvedValue({});
    const user = show(<WorkflowActions issue={approved} />);

    await user.click(button("Send to maintenance"));
    await user.selectOptions(
      await screen.findByLabelText("Maintenance officer"),
      "Officer Two (1 open job)",
    );
    await user.type(screen.getByLabelText(/Instructions/), "Use the ladder");
    await user.click(button("Send to maintenance"));

    expect(post).toHaveBeenCalledWith("/issues/i1/assignment", {
      officer_id: "o2",
      instructions: "Use the ladder",
    });
  });

  it("explains what to do when there is no officer", async () => {
    vi.spyOn(api, "get").mockResolvedValue([]);
    const user = show(<WorkflowActions issue={approved} />);
    await user.click(button("Send to maintenance"));
    expect(
      await screen.findByText(/There is no maintenance officer yet/),
    ).toBeInTheDocument();
  });
});

describe("the officer", () => {
  it("must say how many workers before work starts", async () => {
    const patch = vi.spyOn(api, "patch").mockResolvedValue({});
    const assigned = issue(
      { status: "assigned" },
      { allowed_transitions: ["approved", "in_progress"] },
    );
    const user = show(<WorkflowActions issue={assigned} asOfficer />);

    await user.click(button("Start work"));
    await user.click(button("Start work"));
    expect(patch).not.toHaveBeenCalled();

    await user.type(screen.getByLabelText("Number of workers"), "4");
    await user.click(button("Start work"));
    expect(patch).toHaveBeenCalledWith(
      "/issues/i1/status",
      expect.objectContaining({ status: "in_progress", worker_count: 4 }),
    );
  });

  it("goes to the job list after returning an issue, without opening it again", async () => {
    const get = vi.spyOn(api, "get").mockRejectedValue(new Error("404"));
    const patch = vi.spyOn(api, "patch").mockResolvedValue({});
    const assigned = issue(
      { status: "assigned" },
      { allowed_transitions: ["approved", "in_progress"] },
    );
    const user = show(<WorkflowActions issue={assigned} asOfficer />);

    await user.click(button("Return to chairman"));
    await user.type(
      screen.getByLabelText("Reason (required)"),
      "Needs roofers",
    );
    await user.click(button("Return to chairman"));

    expect(patch).toHaveBeenCalledWith("/issues/i1/status", {
      status: "approved",
      reason: "Needs roofers",
    });
    expect(push).toHaveBeenCalledWith("/issues");
    expect(get).not.toHaveBeenCalled();
  });

  it("sends an update only when there is something new", async () => {
    const patch = vi.spyOn(api, "patch").mockResolvedValue({});
    const assignment = {
      officer,
      officer_available: true,
      instructions: null,
      worker_count: 3,
      assigned_at: "2027-01-02T08:00:00Z",
      started_at: "2027-01-02T09:00:00Z",
    };
    const running = issue(
      { status: "in_progress", assignment },
      { can_update_workers: true },
    );
    const user = show(
      <MaintenanceCard issue={running} assignment={assignment} />,
    );

    expect(button("Send update")).toBeDisabled();
    await user.type(screen.getByLabelText(/Progress note/), "Half done");
    await user.click(button("Send update"));
    expect(patch).toHaveBeenCalledWith("/issues/i1/assignment", {
      worker_count: 3,
      note: "Half done",
    });
  });
});

describe("parseWorkers", () => {
  it("accepts whole numbers from 1 to 1000", () => {
    expect(["1", " 12 ", "1000"].map(parseWorkers)).toEqual([1, 12, 1000]);
    for (const bad of ["", "0", "-2", "1.5", "1001", "many"])
      expect(parseWorkers(bad)).toBeUndefined();
  });
});

it("never sends a note for the officer to everyone", async () => {
  vi.spyOn(api, "get").mockResolvedValue([]);
  const post = vi.spyOn(api, "post").mockResolvedValue({});
  const client = new QueryClient();
  const page = (can_comment_maintenance: boolean) => (
    <QueryClientProvider client={client}>
      <Comments
        issue={issue(
          {},
          { can_comment_internal: true, can_comment_maintenance },
        )}
      />
    </QueryClientProvider>
  );
  const { rerender } = render(page(true));
  const user = userEvent.setup();
  await user.click(screen.getByLabelText("Maintenance officer"));
  await user.type(screen.getByLabelText("Add a comment"), "Too expensive");

  rerender(page(false)); // the chairman takes the issue back
  expect(button("Post comment")).toBeDisabled();
  await user.click(screen.getByLabelText("Chairman and admin"));
  await user.click(button("Post comment"));
  expect(post).toHaveBeenCalledWith("/issues/i1/comments", {
    content: "Too expensive",
    visibility: "internal",
  });
});

describe("visibilityOptions", () => {
  const values = (extra: Partial<IssuePermissions>) =>
    visibilityOptions({ ...permissions, ...extra }).map((o) => o.value);

  it("offers each person only what they can use", () => {
    expect(values({})).toEqual(["reporter_visible"]);
    expect(values({ can_comment_maintenance: true })).toEqual([
      "maintenance",
      "reporter_visible",
    ]);
    expect(
      values({ can_comment_internal: true, can_comment_maintenance: true }),
    ).toEqual(["reporter_visible", "maintenance", "internal"]);
  });
});
