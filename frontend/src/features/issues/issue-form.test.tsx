import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { api } from "@/lib/api-client";
import { FakeRecognition, installFakeSpeech } from "@/test/fake-speech";
import type { ReportDraft } from "@/types/assistant";

import { IssueForm } from "./issue-form";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), back: vi.fn() }),
}));
vi.mock("@/features/auth/api", () => ({
  useMe: () => ({
    data: {
      roles: [
        {
          role: "teacher",
          department_id: "d1",
          department_name: "Computer Science",
        },
      ],
    },
  }),
}));
vi.mock("./image-uploader", () => ({
  ImageUploader: () => null,
  summarize: () => ({ uploadIds: [], pending: 0, failed: 0 }),
}));

const place = (building_id: string, room_id: string | null, label: string) => ({
  department_id: "d1",
  building_id,
  floor_id: room_id && `${building_id}-f1`,
  room_id,
  label,
});
const n4 = place("theatres", "n4", "CS Lecture Theatres · First Floor · N4");
const draft: ReportDraft = {
  place: n4,
  place_options: [],
  place_note: null,
  category_id: "c1",
  priority: "high",
  title: "Fan is noisy",
  description: "The fan is noisy.",
  written_by_model: true,
};
let provider: string;

const category = {
  is_financial: false,
  template_title: null,
  template_description: null,
};
const lists: Record<string, unknown> = {
  "/categories": [
    { ...category, id: "c1", name: "Lighting" },
    { ...category, id: "c2", name: "Plumbing" },
  ],
  "/buildings": [
    { id: "theatres", name: "CS Lecture Theatres" },
    { id: "labs", name: "CS Labs" },
  ],
  "/floors": [
    { id: "theatres-f1", name: "First Floor" },
    { id: "labs-f1", name: "Labs Floor" },
  ],
  "/rooms": [{ id: "n4", room_number: "N4", room_name: null }],
};

beforeEach(() => {
  provider = "ollama";
  installFakeSpeech();
  vi.spyOn(api, "get").mockImplementation(async (path: string) =>
    path === "/assistant/status"
      ? { available: true, provider }
      : (lists[path] ?? []),
  );
});
afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

async function show(answer: ReportDraft) {
  const post = vi.spyOn(api, "post").mockResolvedValue(answer);
  render(
    <QueryClientProvider
      client={
        new QueryClient({ defaultOptions: { queries: { retry: false } } })
      }
    >
      <IssueForm />
    </QueryClientProvider>,
  );
  await screen.findByLabelText("The problem in your own words");
  return post;
}
const fill = () =>
  userEvent.click(screen.getByRole("button", { name: "Fill in the form" }));
const own = () => screen.getByLabelText("The problem in your own words");

describe("a spoken report", () => {
  it("fills in the form, including lists that load later", async () => {
    const post = await show(draft);
    await userEvent.click(
      screen.getByRole("button", { name: "Speak the problem" }),
    );
    act(() => FakeRecognition.last?.hear("location is N4"));
    act(() => FakeRecognition.last?.hear("the fan is noisy"));
    expect(own()).toHaveValue("location is N4 the fan is noisy");
    // Sent only after the last words have arrived.
    expect(
      screen.getByRole("button", { name: "Fill in the form" }),
    ).toBeDisabled();
    await userEvent.click(
      screen.getByRole("button", { name: "Stop speaking the problem" }),
    );
    await fill();

    expect(post).toHaveBeenCalledWith("/assistant/report-draft", {
      text: "location is N4 the fan is noisy",
    });
    await waitFor(() =>
      expect(screen.getByLabelText("Room (optional)")).toHaveValue("n4"),
    );
    expect(screen.getByLabelText("Building")).toHaveValue("theatres");
    expect(screen.getByLabelText("Floor")).toHaveValue("theatres-f1");
    expect(screen.getByLabelText("Category")).toHaveValue("c1");
    expect(screen.getByLabelText("Priority")).toHaveValue("high");
    expect(screen.getByLabelText("Title")).toHaveValue("Fan is noisy");
    expect(screen.getAllByText("From your report")).toHaveLength(5);

    await userEvent.type(screen.getByLabelText("Title"), "!");
    expect(screen.getAllByText("From your report")).toHaveLength(4);
    expect(post).toHaveBeenCalledTimes(1); // nothing was submitted
  });

  it("does not overwrite what was typed", async () => {
    await show(draft);
    await userEvent.type(screen.getByLabelText("Title"), "My title");
    await userEvent.type(own(), "the fan is noisy");
    await fill();
    expect(
      await screen.findByText("Kept what you had entered: title."),
    ).toBeVisible();
    expect(screen.getByLabelText("Title")).toHaveValue("My title");
  });

  it("asks when the place contradicts itself", async () => {
    const note = "N4 is in CS Lecture Theatres, not in CS Labs.";
    await show({
      ...draft,
      place: null,
      place_note: note,
      place_options: [n4, place("labs", null, "CS Labs")],
    });
    await userEvent.type(own(), "N4 in CS Labs");
    await fill();
    expect(await screen.findByText(note)).toBeVisible();
    expect(screen.getByLabelText("Building")).toHaveValue("");

    await userEvent.click(screen.getByRole("button", { name: n4.label }));
    await waitFor(() =>
      expect(screen.getByLabelText("Room (optional)")).toHaveValue("n4"),
    );
    expect(screen.queryByText(note)).toBeNull();

    await userEvent.click(screen.getByRole("button", { name: "CS Labs" }));
    await waitFor(() =>
      expect(screen.getByLabelText("Building")).toHaveValue("labs"),
    );
    expect(screen.getByLabelText("Floor")).toHaveValue("");
  });

  it("asks what is wrong when only a place was named", async () => {
    await show({
      ...draft,
      category_id: null,
      priority: null,
      title: null,
      description: null,
      written_by_model: false,
    });
    await userEvent.type(own(), "location is N4");
    await fill();
    expect(await screen.findByText(/What is wrong there/)).toBeVisible();
    await waitFor(() =>
      expect(screen.getByLabelText("Room (optional)")).toHaveValue("n4"),
    );
    expect(screen.getByLabelText("Title")).toHaveValue("");
  });

  it("says when the text goes to Google", async () => {
    provider = "gemini";
    await show(draft);
    expect(await screen.findByText(/sent to Google Gemini/)).toBeVisible();
  });
});

it("adds spoken words to the description", async () => {
  await show(draft);
  const description = screen.getByLabelText("Description");
  await userEvent.type(description, "The fan");
  await userEvent.click(
    screen.getByRole("button", { name: "Speak more details" }),
  );
  act(() => FakeRecognition.last?.hear("is broken"));
  expect(description).toHaveValue("The fan is broken");
});
