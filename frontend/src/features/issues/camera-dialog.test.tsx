import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { FakeRecorder, fakeStream, stubCamera } from "@/test/fake-camera";

import { MAX_VIDEO_MS } from "./camera-capture";
import { CameraDialog } from "./camera-dialog";
import { HOLD_MS } from "./shutter-button";

const wait = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));

async function open({ remaining = 5, ready = true } = {}) {
  const onCapture = vi.fn<(file: File) => void>();
  const onOpenChange = vi.fn();
  const view = render(
    <CameraDialog
      open
      onOpenChange={onOpenChange}
      remaining={remaining}
      status=""
      onCapture={onCapture}
    />,
  );
  await wait(0);
  if (ready) fireEvent.loadedMetadata(screen.getByLabelText("Camera view"));
  return { onCapture, onOpenChange, view };
}

const shutter = () =>
  screen.getByRole("button", { name: /Take photo|recording/ });
const capturedTypes = (onCapture: ReturnType<typeof vi.fn>) =>
  onCapture.mock.calls.map(([file]) => (file as File).type);

beforeEach(() => {
  vi.useFakeTimers();
  // jsdom has no camera frames, no canvas and no media element source.
  Object.defineProperty(HTMLMediaElement.prototype, "srcObject", {
    configurable: true,
    writable: true,
    value: null,
  });
  vi.spyOn(HTMLVideoElement.prototype, "videoWidth", "get").mockReturnValue(
    640,
  );
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  vi.spyOn(HTMLCanvasElement.prototype, "toBlob").mockImplementation((done) =>
    done(new Blob(["jpeg"])),
  );
});

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("CameraDialog", () => {
  it("takes a photo on a tap", async () => {
    stubCamera();
    const { onCapture } = await open();

    fireEvent.pointerDown(shutter(), { button: 0 });
    await wait(HOLD_MS - 50);
    fireEvent.pointerUp(shutter());
    fireEvent.click(shutter());
    await wait(HOLD_MS);

    expect(capturedTypes(onCapture)).toEqual(["image/jpeg"]);
  });

  it("records while held and stops on release", async () => {
    stubCamera();
    const { onCapture } = await open();

    fireEvent.pointerDown(shutter(), { button: 0 });
    await wait(HOLD_MS);
    await wait(3_100);
    expect(shutter()).toHaveAccessibleName("Stop recording");
    expect(screen.getByText("0:03 / 0:15")).toBeInTheDocument();
    expect(onCapture).not.toHaveBeenCalled();
    fireEvent.pointerUp(shutter());
    fireEvent.click(shutter());
    await wait(0);

    expect(capturedTypes(onCapture)).toEqual(["video/mp4"]);
    expect(shutter()).toHaveAccessibleName("Take photo");
  });

  it("adds one video, and no photo, when held past the limit", async () => {
    stubCamera();
    const { onCapture } = await open();

    fireEvent.pointerDown(shutter(), { button: 0 });
    await wait(HOLD_MS + MAX_VIDEO_MS + 1_000);
    fireEvent.pointerUp(shutter());
    fireEvent.click(shutter());
    await wait(0);

    expect(capturedTypes(onCapture)).toEqual(["video/mp4"]);
  });

  it("records without holding through the Video switch", async () => {
    stubCamera();
    const { onCapture } = await open();
    fireEvent.click(screen.getByRole("button", { name: "Video" }));

    fireEvent.click(shutter()); // as sent by a keyboard or screen reader
    await wait(2_000);
    expect(shutter()).toHaveAccessibleName("Stop recording");
    fireEvent.click(shutter());
    await wait(0);

    expect(capturedTypes(onCapture)).toEqual(["video/mp4"]);
  });

  it("turns the camera off and drops the video when closed", async () => {
    const stream = fakeStream();
    stubCamera(vi.fn(async () => stream));
    const { onCapture, view } = await open();
    fireEvent.pointerDown(shutter(), { button: 0 });
    await wait(HOLD_MS + 2_000);

    view.unmount();

    for (const track of stream.getTracks())
      expect(track.stop).toHaveBeenCalled();
    expect(FakeRecorder.last?.state).toBe("inactive");
    expect(onCapture).not.toHaveBeenCalled();
  });

  it("keeps a running video when Done is pressed", async () => {
    stubCamera();
    const { onCapture, onOpenChange } = await open();
    fireEvent.click(screen.getByRole("button", { name: "Video" }));
    fireEvent.click(shutter());
    await wait(2_000);

    fireEvent.click(screen.getByRole("button", { name: "Done" }));
    await wait(0);

    expect(capturedTypes(onCapture)).toEqual(["video/mp4"]);
    expect(onOpenChange).toHaveBeenCalledExactlyOnceWith(false);
  });

  it("releases the camera while another app is in front, then reopens it", async () => {
    const stream = fakeStream();
    const getUserMedia = stubCamera(vi.fn(async () => stream));
    await open();
    const hidden = vi.spyOn(document, "hidden", "get").mockReturnValue(true);
    fireEvent(document, new Event("visibilitychange"));
    expect(stream.getVideoTracks()[0]?.stop).toHaveBeenCalled();

    hidden.mockReturnValue(false);
    fireEvent(document, new Event("visibilitychange"));
    await wait(0);

    expect(getUserMedia).toHaveBeenCalledTimes(2);
  });

  it("keeps the video when the phone switches apps while recording", async () => {
    stubCamera();
    const { onCapture } = await open();
    fireEvent.pointerDown(shutter(), { button: 0 });
    await wait(HOLD_MS + 2_000);

    vi.spyOn(document, "hidden", "get").mockReturnValue(true);
    fireEvent(document, new Event("visibilitychange"));
    // A real recorder stops by itself once its tracks have stopped.
    act(() => FakeRecorder.last?.stop());

    expect(capturedTypes(onCapture)).toEqual(["video/mp4"]);
  });

  it("releases a camera that opens after the screen was closed", async () => {
    const stream = fakeStream();
    let allow: (stream: MediaStream) => void = () => undefined;
    stubCamera(vi.fn(() => new Promise<MediaStream>((r) => (allow = r))));
    const { view } = await open({ ready: false });

    view.unmount();
    allow(stream);
    await wait(0);

    expect(stream.getVideoTracks()[0]?.stop).toHaveBeenCalled();
  });

  it("switches to the front camera and releases the back one", async () => {
    const stream = fakeStream();
    const getUserMedia = stubCamera(vi.fn(async () => stream));
    await open();

    fireEvent.click(screen.getByRole("button", { name: "Switch camera" }));
    await wait(0);

    expect(stream.getVideoTracks()[0]?.stop).toHaveBeenCalled();
    expect(getUserMedia).toHaveBeenLastCalledWith(
      expect.objectContaining({
        video: expect.objectContaining({ facingMode: { ideal: "user" } }),
      }),
    );
  });

  it("says when a video could not be recorded, even after Done", async () => {
    stubCamera();
    const { onCapture, onOpenChange } = await open();
    fireEvent.click(screen.getByRole("button", { name: "Video" }));
    fireEvent.click(shutter());
    await wait(500);
    fireEvent.click(screen.getByRole("button", { name: "Done" }));

    act(() => FakeRecorder.last?.fail());

    expect(screen.getByRole("alert")).toHaveTextContent(
      /could not be recorded/,
    );
    expect(onCapture).not.toHaveBeenCalled();
    expect(onOpenChange).not.toHaveBeenCalled();
  });

  it("takes a photo on a slow tap when the browser cannot record", async () => {
    stubCamera();
    FakeRecorder.supported = /nothing/;
    const { onCapture } = await open();

    fireEvent.pointerDown(shutter(), { button: 0 });
    await wait(HOLD_MS + 200);
    fireEvent.pointerUp(shutter());
    await wait(0);

    expect(capturedTypes(onCapture)).toEqual(["image/jpeg"]);
  });

  it("explains a refused camera and tries again", async () => {
    const refused = new DOMException("", "NotAllowedError");
    const getUserMedia = stubCamera(vi.fn().mockRejectedValue(refused));
    await open({ ready: false });
    expect(screen.getByRole("alert")).toHaveTextContent(/access is blocked/);
    expect(shutter()).toBeDisabled();

    getUserMedia.mockResolvedValue(fakeStream());
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    await wait(0);

    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("says when videos will have no sound", async () => {
    stubCamera(vi.fn(async () => fakeStream({ sound: false })));
    await open();
    expect(screen.getByText("Videos have no sound")).toBeInTheDocument();
  });

  it("takes nothing more once the issue is full", async () => {
    stubCamera();
    await open({ remaining: 0 });
    expect(shutter()).toBeDisabled();
    expect(screen.getByRole("status")).toHaveTextContent(/reached the limit/);
  });
});
