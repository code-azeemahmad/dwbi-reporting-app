import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";

import { api } from "@/lib/api-client";
import type { IssueDetail } from "@/types/api";

import { Comments } from "./comments";

afterEach(() => vi.restoreAllMocks());

const issue = {
  id: "i1",
  permissions: { can_comment: true },
} as IssueDetail;

async function postFirst() {
  let answer: (value: unknown) => void = () => {};
  vi.spyOn(api, "get").mockResolvedValue([]);
  vi.spyOn(api, "post").mockReturnValue(
    new Promise((resolve) => {
      answer = resolve;
    }),
  );
  render(
    <QueryClientProvider client={new QueryClient()}>
      <Comments issue={issue} />
    </QueryClientProvider>,
  );
  const box = screen.getByLabelText("Add a comment");
  await userEvent.type(box, "First");
  await userEvent.click(screen.getByRole("button", { name: "Post comment" }));
  return { box, arrive: () => act(async () => answer({ id: "c1" })) };
}

it("empties the box once a comment is posted", async () => {
  const { box, arrive } = await postFirst();
  await arrive();
  await waitFor(() => expect(box).toHaveValue(""));
});

it("keeps what is typed while the last comment is still being sent", async () => {
  const { box, arrive } = await postFirst();
  await userEvent.clear(box);
  await userEvent.type(box, "Second");
  await arrive();
  await waitFor(() =>
    expect(screen.getByRole("button", { name: "Post comment" })).toBeEnabled(),
  );
  expect(box).toHaveValue("Second");
});
