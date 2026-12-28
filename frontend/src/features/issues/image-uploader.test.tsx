import { act, fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";

import { stubCamera } from "@/test/fake-camera";

import { ImageUploader, type UploadItem } from "./image-uploader";
import * as upload from "./upload";

const uploadImage = vi.spyOn(upload, "uploadImage");

function Uploader({ maxFiles }: { maxFiles?: number }) {
  const [items, setItems] = useState<UploadItem[]>([]);
  return (
    <ImageUploader items={items} onChange={setItems} maxFiles={maxFiles} />
  );
}

const photoFile = (name: string) =>
  new File(["jpeg"], name, { type: "image/jpeg" });
const pick = (container: HTMLElement, ...files: File[]) =>
  fireEvent.change(container.querySelector("input[type=file]")!, {
    target: { files },
  });
const leavePage = () => {
  const event = new Event("beforeunload", { cancelable: true });
  window.dispatchEvent(event);
  return event.defaultPrevented;
};

beforeEach(() => {
  uploadImage.mockReset().mockReturnValue(new Promise(() => undefined));
  let next = 0;
  URL.createObjectURL = vi.fn(() => `blob:preview-${++next}`);
  URL.revokeObjectURL = vi.fn();
});

afterEach(() => {
  vi.unstubAllGlobals();
});

it("keeps to the limit when two photos are still being encoded", async () => {
  stubCamera();
  Object.defineProperty(HTMLMediaElement.prototype, "srcObject", {
    configurable: true,
    writable: true,
    value: null,
  });
  vi.spyOn(HTMLVideoElement.prototype, "videoWidth", "get").mockReturnValue(
    640,
  );
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  const encoders: BlobCallback[] = [];
  vi.spyOn(HTMLCanvasElement.prototype, "toBlob").mockImplementation((done) => {
    encoders.push(done);
  });
  render(<Uploader maxFiles={1} />);
  fireEvent.click(screen.getByRole("button", { name: "Add instant photo" }));
  await act(async () => undefined);
  fireEvent.loadedMetadata(screen.getByLabelText("Camera view"));

  const shutter = screen.getByRole("button", { name: "Take photo" });
  fireEvent.click(shutter);
  fireEvent.click(shutter);
  await act(async () => encoders.forEach((done) => done(new Blob(["jpeg"]))));

  expect(encoders).toHaveLength(2);
  expect(uploadImage).toHaveBeenCalledOnce();
});

it("accepts three files for an issue and explains why a fourth is left out", () => {
  const { container } = render(<Uploader />);
  pick(container, ...["a", "b", "c", "d"].map((n) => photoFile(`${n}.jpg`)));

  expect(uploadImage).toHaveBeenCalledTimes(3);
  expect(screen.getByRole("alert")).toHaveTextContent(
    "d.jpg: not added, at most 3 files per issue",
  );
  expect(screen.getByRole("button", { name: "Add photos" })).toBeDisabled();
});

it("says how many more fit when the issue already has files", () => {
  const { container } = render(<Uploader maxFiles={1} />);
  pick(container, photoFile("a.jpg"), photoFile("b.jpg"));

  expect(screen.getByRole("alert")).toHaveTextContent(
    "b.jpg: not added, only 1 can be added",
  );
});

it("frees a place when a file is removed", () => {
  const { container } = render(<Uploader maxFiles={1} />);
  pick(container, photoFile("a.jpg"));
  fireEvent.click(screen.getByRole("button", { name: "Remove a.jpg" }));
  pick(container, photoFile("b.jpg"));

  expect(uploadImage).toHaveBeenCalledTimes(2);
  expect(screen.getByAltText("Preview of b.jpg")).toBeInTheDocument();
});

it("warns before leaving the page only while files are attached", () => {
  const { container } = render(<Uploader maxFiles={2} />);
  expect(leavePage()).toBe(false);

  pick(container, photoFile("a.jpg"));
  expect(leavePage()).toBe(true);

  fireEvent.click(screen.getByRole("button", { name: "Remove a.jpg" }));
  expect(leavePage()).toBe(false);
});

it("shows a preview again after the page was hidden and restored", async () => {
  const { Activity } = await import("react");
  const page = (mode: "visible" | "hidden") => (
    <Activity mode={mode}>
      <Uploader maxFiles={2} />
    </Activity>
  );
  const { container, rerender } = render(page("visible"));
  pick(container, photoFile("a.jpg"));
  const preview = screen.getByAltText("Preview of a.jpg");
  const first = preview.getAttribute("src");

  rerender(page("hidden"));
  expect(URL.revokeObjectURL).toHaveBeenCalledWith(first);
  rerender(page("visible"));

  const second = preview.getAttribute("src");
  expect(second).toMatch(/^blob:/);
  expect(URL.revokeObjectURL).not.toHaveBeenCalledWith(second);
});
