import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  MAX_VIDEO_MS,
  MIN_VIDEO_MS,
  openCamera,
  recordingType,
  startRecording,
} from "./camera-capture";
import { FakeRecorder, fakeStream, stubCamera } from "@/test/fake-camera";

const denied = () => new DOMException("no", "NotAllowedError");

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("openCamera", () => {
  it("asks for the back camera with sound", async () => {
    const getUserMedia = stubCamera();
    await openCamera("environment");

    expect(getUserMedia).toHaveBeenCalledExactlyOnceWith(
      expect.objectContaining({
        audio: true,
        video: expect.objectContaining({
          facingMode: { ideal: "environment" },
        }),
      }),
    );
  });

  it("falls back to no sound when the microphone is refused", async () => {
    const silent = fakeStream({ sound: false });
    const getUserMedia = stubCamera(
      vi.fn().mockRejectedValueOnce(denied()).mockResolvedValueOnce(silent),
    );

    expect(await openCamera("environment")).toBe(silent);
    expect(getUserMedia).toHaveBeenLastCalledWith(
      expect.objectContaining({ audio: false }),
    );
  });

  it.each([
    ["NotAllowedError", "denied"],
    ["NotFoundError", "missing"],
    ["NotReadableError", "busy"],
    ["AbortError", "unknown"],
  ])("explains %s as %s", async (name, problem) => {
    stubCamera(vi.fn().mockRejectedValue(new DOMException("", name)));
    await expect(openCamera("user")).rejects.toMatchObject({ problem });
  });

  it("says when the page is not served over https", async () => {
    stubCamera();
    vi.stubGlobal("isSecureContext", false);
    await expect(openCamera("user")).rejects.toMatchObject({
      problem: "insecure",
    });
  });
});

describe("startRecording", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    stubCamera();
  });

  it("uses MP4 only with H.264, otherwise WebM", () => {
    expect(recordingType()).toMatch(/^video\/mp4;codecs=avc1/);
    // Chromium without H.264: plain MP4 is "supported" but holds VP9.
    FakeRecorder.supported = /webm|mp4$/;
    expect(recordingType()).toMatch(/^video\/webm/);
    FakeRecorder.supported = /mp4$/;
    expect(recordingType()).toBe("video/mp4");
    FakeRecorder.supported = /nothing/;
    expect(recordingType()).toBeNull();
  });

  it("stops by itself after 15 seconds and returns a plainly typed file", () => {
    const onEnd = vi.fn<(file: File | null) => void>();
    startRecording(fakeStream(), onEnd);

    vi.advanceTimersByTime(MAX_VIDEO_MS - 1);
    expect(onEnd).not.toHaveBeenCalled();
    vi.advanceTimersByTime(1);

    expect(onEnd).toHaveBeenCalledOnce();
    const file = onEnd.mock.calls[0]?.[0];
    expect(file?.type).toBe("video/mp4");
    expect(file?.name).toMatch(/^video-\d{8}-\d{6}\.mp4$/);
  });

  it("records at least a second when released at once", () => {
    const onEnd = vi.fn();
    startRecording(fakeStream(), onEnd).stop();

    vi.advanceTimersByTime(MIN_VIDEO_MS - 1);
    expect(onEnd).not.toHaveBeenCalled();
    vi.advanceTimersByTime(1);
    expect(onEnd).toHaveBeenCalledExactlyOnceWith(expect.any(File));
  });

  it("stops before the file outgrows the upload limit", () => {
    const onEnd = vi.fn();
    startRecording(fakeStream(), onEnd);

    FakeRecorder.last?.emit(9 * 1024 * 1024 + 1);

    expect(onEnd).toHaveBeenCalledOnce();
  });

  it("drops a cancelled recording", () => {
    const onEnd = vi.fn();
    startRecording(fakeStream(), onEnd).cancel();
    expect(onEnd).not.toHaveBeenCalled();
  });

  it("reports a recording the browser failed to make", () => {
    const onEnd = vi.fn();
    startRecording(fakeStream(), onEnd);
    FakeRecorder.last?.fail();
    expect(onEnd).toHaveBeenCalledExactlyOnceWith(null);
  });
});
