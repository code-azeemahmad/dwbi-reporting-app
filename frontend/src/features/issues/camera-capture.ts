/**
 * In-app camera: opens the stream, takes photos and records short videos (ADR-016).
 * Everything stays in memory. Nothing here may write to the phone: no `<input capture>`
 * and no download links, because phones save those captures to the gallery.
 */

import { UPLOAD_MAX_BYTES } from "@/lib/config";

export const MAX_VIDEO_MS = 15_000;
/** Anything shorter may hold no complete frame, so a quick release still records this much. */
export const MIN_VIDEO_MS = 1_000;
/** Stop early if a device ignores the bitrate; the server refuses files over its limit. */
const MAX_VIDEO_BYTES = UPLOAD_MAX_BYTES * 0.9;
/** Low enough that a full-length video fits a small upload limit. */
const VIDEO_BITS_PER_SECOND = Math.min(
  2_500_000,
  Math.floor((MAX_VIDEO_BYTES * 8 * 0.8) / (MAX_VIDEO_MS / 1000)),
);
const CHUNK_MS = 1_000;
const JPEG_QUALITY = 0.85;

// H.264 in MP4 first: every phone plays it (level 4.0 covers 1080p). Plain "video/mp4" comes
// last, because browsers without H.264 then write VP9 into the MP4, which many players show
// without a picture.
const RECORDING_TYPES = [
  "video/mp4;codecs=avc1.42E028,mp4a.40.2",
  "video/mp4;codecs=avc1.42E01E,mp4a.40.2",
  "video/webm;codecs=vp8,opus",
  "video/webm",
  "video/mp4",
];

export type Facing = "environment" | "user";
export type CameraProblem =
  | "insecure"
  | "unsupported"
  | "denied"
  | "missing"
  | "busy"
  | "recording"
  | "unknown";

export const CAMERA_PROBLEMS: Record<CameraProblem, string> = {
  insecure:
    "The camera only works when the site is opened over a secure (https) address. Use “Add photos” instead.",
  unsupported:
    "This browser cannot use the camera. Update it, or use “Add photos” instead.",
  denied:
    "Camera access is blocked. Allow the camera for this site in your browser settings, then try again.",
  missing: "No camera was found on this device. Use “Add photos” instead.",
  busy: "Another app is using the camera. Close it, then try again.",
  recording:
    "The video could not be recorded. Try again, or take a photo instead.",
  unknown: "The camera could not be started. Try again, or use “Add photos”.",
};

export class CameraError extends Error {
  constructor(readonly problem: CameraProblem) {
    super(CAMERA_PROBLEMS[problem]);
    this.name = "CameraError";
  }
}

function toCameraError(error: unknown): CameraError {
  const name = error instanceof DOMException ? error.name : "";
  if (name === "NotAllowedError") return new CameraError("denied");
  if (name === "NotFoundError") return new CameraError("missing");
  if (name === "NotReadableError") return new CameraError("busy");
  return new CameraError("unknown");
}

/**
 * Open the camera with sound. The microphone is requested now, not when recording starts:
 * a permission prompt would interrupt the hold. Without a microphone, video is silent.
 */
export async function openCamera(facing: Facing): Promise<MediaStream> {
  if (!window.isSecureContext) throw new CameraError("insecure");
  if (!navigator.mediaDevices?.getUserMedia)
    throw new CameraError("unsupported");
  const video: MediaTrackConstraints = {
    facingMode: { ideal: facing },
    width: { ideal: 1920 },
    height: { ideal: 1080 },
  };
  try {
    return await navigator.mediaDevices.getUserMedia({ video, audio: true });
  } catch {
    try {
      return await navigator.mediaDevices.getUserMedia({ video, audio: false });
    } catch (error) {
      throw toCameraError(error);
    }
  }
}

export function closeCamera(stream: MediaStream | null): void {
  stream?.getTracks().forEach((track) => track.stop());
}

function captureName(kind: "photo" | "video", extension: string): string {
  const now = new Date();
  const two = (n: number) => String(n).padStart(2, "0");
  const date = `${now.getFullYear()}${two(now.getMonth() + 1)}${two(now.getDate())}`;
  const time = `${two(now.getHours())}${two(now.getMinutes())}${two(now.getSeconds())}`;
  return `${kind}-${date}-${time}.${extension}`;
}

/** The current camera frame as a JPEG, at the camera's own resolution. */
export async function takePhoto(video: HTMLVideoElement): Promise<File> {
  const canvas = document.createElement("canvas");
  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;
  canvas.getContext("2d")?.drawImage(video, 0, 0);
  const blob = await new Promise<Blob | null>((resolve) =>
    canvas.toBlob(resolve, "image/jpeg", JPEG_QUALITY),
  );
  if (!blob) throw new CameraError("unknown");
  return new File([blob], captureName("photo", "jpg"), { type: "image/jpeg" });
}

/** The recording format this browser supports, or null when it cannot record. */
export function recordingType(): string | null {
  if (typeof MediaRecorder === "undefined") return null;
  return RECORDING_TYPES.find((t) => MediaRecorder.isTypeSupported(t)) ?? null;
}

export interface Recording {
  /** Finish and keep the video. */
  stop: () => void;
  /** Finish and throw the video away. */
  cancel: () => void;
}

/**
 * Record until stopped, or for MAX_VIDEO_MS. `onEnd` then runs once with the video, or with
 * null when the browser recorded nothing. It does not run for a cancelled recording.
 */
export function startRecording(
  stream: MediaStream,
  onEnd: (file: File | null) => void,
): Recording {
  const mimeType = recordingType();
  if (!mimeType) throw new CameraError("unsupported");
  const recorder = new MediaRecorder(stream, {
    mimeType,
    videoBitsPerSecond: VIDEO_BITS_PER_SECOND,
  });
  const chunks: Blob[] = [];
  const startedAt = performance.now();
  let bytes = 0;
  let cancelled = false;
  let minimumTimer: ReturnType<typeof setTimeout> | undefined;

  const finish = () => {
    if (recorder.state !== "inactive") recorder.stop();
  };
  const maximumTimer = setTimeout(finish, MAX_VIDEO_MS);

  recorder.ondataavailable = (event) => {
    chunks.push(event.data);
    bytes += event.data.size;
    if (bytes > MAX_VIDEO_BYTES) finish();
  };
  // Also fires by itself when the phone takes the camera away.
  recorder.onstop = () => {
    clearTimeout(maximumTimer);
    clearTimeout(minimumTimer);
    if (cancelled) return;
    if (bytes === 0) return onEnd(null);
    // The server and the upload need the plain type, without codecs.
    const type = mimeType.split(";")[0] as string;
    const name = captureName("video", type === "video/mp4" ? "mp4" : "webm");
    onEnd(new File(chunks, name, { type }));
  };
  recorder.start(CHUNK_MS);

  return {
    stop: () => {
      const remaining = MIN_VIDEO_MS - (performance.now() - startedAt);
      if (remaining <= 0) finish();
      else minimumTimer ??= setTimeout(finish, remaining);
    },
    cancel: () => {
      cancelled = true;
      finish();
    },
  };
}
