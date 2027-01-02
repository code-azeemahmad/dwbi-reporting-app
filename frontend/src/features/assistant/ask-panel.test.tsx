import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { api, ApiError } from "@/lib/api-client";
import type { ExploreResult } from "@/types/analytics";
import type { AskResponse, AssistantStatus } from "@/types/assistant";

import { AskPanel } from "./ask-panel";
import { explorerLink } from "./explorer-link";

const result: ExploreResult = {
  meta: {
    data_as_of: "2027-01-01T12:00:00Z",
    data_date: "2027-01-01",
    target_days: 7,
    includes_sample_data: true,
    scope: "department",
    department_id: "d1",
    department_name: "Physics",
  },
  measure: { name: "rooms", label: "Rooms", unit: "count", description: "" },
  row_dimension: {
    name: "building",
    label: "Building",
    is_time: false,
    drill_to: null,
  },
  column_dimension: null,
  columns: [],
  rows: [
    { key: "Main", label: "Main", total: 9, values: [] },
    { key: "Annex", label: "Annex", total: 3, values: [] },
  ],
  total: 12,
  row_count: 2,
  column_count: 0,
  room_label: null,
  sql: null,
};
const query = {
  measure: "rooms",
  rows: "building",
  columns: null,
  filters: { room_type: "Classroom", date_from: null },
};

function answered(split_by: string | null = null): AskResponse {
  return {
    status: "answered",
    message: null,
    parts: [
      {
        sentence: "There are 12 classrooms.",
        understood: [
          { label: "Figure", value: "Rooms" },
          { label: "Room type", value: "Classroom" },
        ],
        result,
        query,
        issues: null,
        issue_total: null,
      },
    ],
    unused: [],
    context: { question: "q", measure: "rooms", split_by, then_by: null },
  };
}

function refused(status: AskResponse["status"], message: string): AskResponse {
  return { status, message, parts: [], unused: [], context: null };
}

const ready: AssistantStatus = { available: true, provider: "ollama" };

async function show(status: AssistantStatus = ready) {
  const get = vi.spyOn(api, "get").mockResolvedValue(status);
  const client = new QueryClient();
  render(
    <QueryClientProvider client={client}>
      <AskPanel />
    </QueryClientProvider>,
  );
  await vi.waitFor(() => expect(get).toHaveBeenCalled());
  return userEvent.setup();
}

const box = () => screen.findByLabelText("Your question");

beforeEach(() => vi.restoreAllMocks());

describe("asking a question", () => {
  it("shows the figure, how it was understood and the way to the explorer", async () => {
    const post = vi.spyOn(api, "post").mockResolvedValue(answered());
    const user = await show();

    await user.type(await box(), "  total classrooms{Enter}");

    expect(await screen.findByText("There are 12 classrooms.")).toBeVisible();
    expect(post).toHaveBeenCalledWith("/assistant/ask", {
      question: "total classrooms",
      previous: null,
    });
    expect(screen.getByText("Classroom")).toBeVisible();
    expect(screen.getByText("Includes sample data")).toBeVisible();
    expect(
      screen.getByRole("link", { name: "Open in Explorer" }),
    ).toHaveAttribute(
      "href",
      "/analytics?tab=explorer&measure=rooms&rows=building&room_type=Classroom",
    );
    // Only a total was asked for, so there is nothing to compare.
    expect(screen.queryByText("Rooms by building")).toBeNull();
  });

  it("draws a comparison when one was asked for", async () => {
    vi.spyOn(api, "post").mockResolvedValue(answered("building"));
    const user = await show();

    await user.type(await box(), "rooms in each building{Enter}");

    expect(await screen.findByText("Rooms by building")).toBeVisible();
    expect(screen.getByText("Annex")).toBeVisible();
  });

  it("sends the last look-up along with a follow-up", async () => {
    const first = answered();
    const post = vi.spyOn(api, "post").mockResolvedValue(first);
    const user = await show();
    await user.click(
      await screen.findByRole("button", {
        name: "What is the total number of classrooms?",
      }),
    );
    await screen.findByText("There are 12 classrooms.");

    await user.clear(await box());
    await user.type(await box(), "and labs?{Enter}");

    expect(post).toHaveBeenLastCalledWith("/assistant/ask", {
      question: "and labs?",
      previous: first.context,
    });
  });

  it("still knows the last look-up after an unclear question", async () => {
    const first = answered();
    const post = vi
      .spyOn(api, "post")
      .mockResolvedValueOnce(first)
      .mockResolvedValueOnce(refused("unclear", "Which one?"))
      .mockResolvedValue(first);
    const user = await show();
    for (const question of ["rooms", "hm hm", "and last year?"]) {
      await user.clear(await box());
      await user.type(await box(), `${question}{Enter}`);
      await vi.waitFor(() =>
        expect(screen.getByRole("button", { name: "Ask" })).toBeEnabled(),
      );
    }
    expect(post).toHaveBeenLastCalledWith("/assistant/ask", {
      question: "and last year?",
      previous: first.context,
    });
  });

  it("names the words it did not use", async () => {
    vi.spyOn(api, "post").mockResolvedValue({
      ...answered(),
      unused: ["projector"],
    });
    const user = await show();
    await user.type(await box(), "projector rooms{Enter}");
    expect(
      await screen.findByText("Not used in this answer: projector"),
    ).toBeVisible();
  });
});

describe("without an answer", () => {
  it("says what the assistant cannot do", async () => {
    vi.spyOn(api, "post").mockResolvedValue(
      refused("unsupported", "I have no data for this one."),
    );
    const user = await show();
    await user.type(await box(), "Who won?{Enter}");
    expect(
      await screen.findByText("I have no data for this one."),
    ).toBeVisible();
  });

  it("shows an error and keeps the question", async () => {
    vi.spyOn(api, "post").mockRejectedValue(
      new ApiError(429, "rate_limited", "Please wait a few minutes."),
    );
    const user = await show();
    await user.type(await box(), "How many rooms?{Enter}");
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Please wait a few minutes.",
    );
    expect(await box()).toHaveValue("How many rooms?");
  });

  it("is hidden where no model is set up", async () => {
    await show({ available: false, provider: "none" });
    expect(screen.queryByText("Ask about your data")).toBeNull();
  });

  it("says so when the model is not running", async () => {
    await show({ available: false, provider: "ollama" });
    expect(await box()).toBeDisabled();
    expect(screen.getByText(/not running right now/)).toBeVisible();
  });

  it("says when questions are sent to Google", async () => {
    await show({ available: true, provider: "gemini" });
    expect(await screen.findByText(/sent to Google Gemini/)).toBeVisible();
  });
});

it("links to the explorer with the filters that are set", () => {
  expect(
    explorerLink({
      measure: "issues",
      rows: "month",
      columns: "building",
      filters: { category_id: "c1", priority: null },
    }),
  ).toBe(
    "/analytics?tab=explorer&measure=issues&rows=month&columns=building&category_id=c1",
  );
});
