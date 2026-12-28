import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";

import { api } from "@/lib/api-client";
import type { IssueDetail } from "@/types/api";

import * as upload from "../upload";
import { ImageGallery } from "./image-gallery";

const issue = (remaining_files: number) =>
  ({
    id: "i1",
    remaining_files,
    permissions: { can_add_images: true },
  }) as IssueDetail;

function gallery() {
  const client = new QueryClient();
  const page = (remaining: number) => (
    <QueryClientProvider client={client}>
      <ImageGallery issue={issue(remaining)} canDelete={() => false} />
    </QueryClientProvider>
  );
  const view = render(page(3));
  return {
    pick: (...names: string[]) =>
      fireEvent.change(view.container.querySelector("input[type=file]")!, {
        target: {
          files: names.map((n) => new File(["x"], n, { type: "image/jpeg" })),
        },
      }),
    setRemaining: (remaining: number) => view.rerender(page(remaining)),
  };
}

beforeEach(() => {
  vi.spyOn(api, "get").mockResolvedValue([]);
  vi.spyOn(upload, "uploadImage").mockImplementation(async (file) => ({
    ...({} as Awaited<ReturnType<typeof upload.uploadImage>>),
    id: file.name,
  }));
  URL.createObjectURL = vi.fn(() => "blob:preview");
  URL.revokeObjectURL = vi.fn();
});

it("offers no upload when the issue is full", () => {
  gallery().setRemaining(0);

  expect(
    screen.getByText("This issue has the maximum of 3 files."),
  ).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Add photos" })).toBeNull();
});

it("keeps chosen photos when someone else takes the last places", async () => {
  const { pick, setRemaining } = gallery();
  pick("a.jpg", "b.jpg");
  expect(
    await screen.findByRole("button", { name: "Attach 2 files" }),
  ).toBeEnabled();

  setRemaining(1);

  expect(screen.getByAltText("Preview of a.jpg")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Attach 2 files" })).toBeDisabled();
  expect(screen.getByText(/Remove 1 to continue/)).toBeInTheDocument();

  setRemaining(0);
  expect(screen.getByAltText("Preview of a.jpg")).toBeInTheDocument();
});
