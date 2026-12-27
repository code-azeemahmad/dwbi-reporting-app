import { vi } from "vitest";

/** A camera stream whose tracks remember being stopped. */
export function fakeStream({ sound = true } = {}): MediaStream {
  const track = () => ({ stop: vi.fn(), addEventListener: vi.fn() });
  const video = [track()];
  const audio = sound ? [track()] : [];
  return {
    getVideoTracks: () => video,
    getAudioTracks: () => audio,
    getTracks: () => [...video, ...audio],
  } as unknown as MediaStream;
}

/** Minimal MediaRecorder: one chunk of data on stop, like the real one. */
export class FakeRecorder {
  static supported = /mp4|webm/;
  static last: FakeRecorder | undefined;
  static isTypeSupported = (type: string) => FakeRecorder.supported.test(type);
  state = "inactive";
  ondataavailable?: (event: { data: Blob }) => void;
  onstop?: () => void;

  constructor() {
    FakeRecorder.last = this;
  }
  start() {
    this.state = "recording";
  }
  emit(size: number) {
    this.ondataavailable?.({ data: new Blob([new Uint8Array(size)]) });
  }
  stop() {
    this.state = "inactive";
    this.emit(8);
    this.onstop?.();
  }
  /** The encoder gave up: the browser stops without any data. */
  fail() {
    this.state = "inactive";
    this.onstop?.();
  }
}

type GetUserMedia = () => Promise<MediaStream>;

/** Install a working camera in jsdom, which has none. Undo with vi.unstubAllGlobals(). */
export function stubCamera(
  getUserMedia = vi.fn<GetUserMedia>(async () => fakeStream()),
) {
  FakeRecorder.supported = /mp4|webm/;
  FakeRecorder.last = undefined;
  vi.stubGlobal("isSecureContext", true);
  vi.stubGlobal("MediaRecorder", FakeRecorder);
  vi.stubGlobal(
    "navigator",
    Object.assign(Object.create(navigator) as Navigator, {
      mediaDevices: { getUserMedia },
    }),
  );
  return getUserMedia;
}
