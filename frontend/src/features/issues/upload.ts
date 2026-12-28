import {
  ApiError,
  buildUrl,
  refreshSession,
  type ApiErrorBody,
} from "@/lib/api-client";
import { UPLOAD_MAX_BYTES, UPLOAD_MAX_MB } from "@/lib/config";
import type { UploadResult } from "@/types/api";

export const ACCEPTED_IMAGE_TYPES = [
  "image/jpeg",
  "image/png",
  "image/webp",
] as const;
/** Recorded by the in-app camera only; the file picker offers images. */
export const CAPTURED_VIDEO_TYPES = ["video/mp4", "video/webm"] as const;
/** Photos, videos and documents together, per issue. The API enforces it. */
export const MAX_FILES = 3;

export const isVideoType = (type: string) => type.startsWith("video/");

function send(
  file: File,
  onProgress: (pct: number) => void,
): Promise<XMLHttpRequest> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", buildUrl("/uploads"));
    xhr.withCredentials = true;
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable)
        onProgress(Math.round((e.loaded / e.total) * 100));
    };
    xhr.onload = () => resolve(xhr);
    xhr.onerror = () =>
      reject(new ApiError(0, "network_error", "Network error during upload"));
    const form = new FormData();
    form.append("file", file);
    xhr.send(form);
  });
}

function parseError(xhr: XMLHttpRequest): ApiError {
  let body: ApiErrorBody | undefined;
  try {
    body = JSON.parse(xhr.responseText) as ApiErrorBody;
  } catch {
    body = undefined;
  }
  return new ApiError(
    xhr.status,
    body?.error?.code ?? "upload_failed",
    body?.error?.message ?? "Upload failed",
  );
}

/** Upload one photo or video with progress reporting; retries once after refreshing an expired session. */
export async function uploadImage(
  file: File,
  onProgress: (pct: number) => void,
): Promise<UploadResult> {
  let xhr = await send(file, onProgress);
  if (xhr.status === 401 && (await refreshSession())) {
    xhr = await send(file, onProgress);
  }
  if (xhr.status < 200 || xhr.status >= 300) throw parseError(xhr);
  return JSON.parse(xhr.responseText) as UploadResult;
}

/** Client-side pre-check (the server re-validates content, size and type). */
export function validateImageFile(file: File): string | null {
  if (!(ACCEPTED_IMAGE_TYPES as readonly string[]).includes(file.type)) {
    return "Only JPEG, PNG and WebP images are allowed";
  }
  if (file.size > UPLOAD_MAX_BYTES)
    return `Images must be ${UPLOAD_MAX_MB} MB or smaller`;
  return null;
}

/** The same pre-check for a photo or video taken with the in-app camera. */
export function validateCapture(file: File): string | null {
  if (!isVideoType(file.type)) return validateImageFile(file);
  if (!(CAPTURED_VIDEO_TYPES as readonly string[]).includes(file.type)) {
    return "This phone's video format is not supported";
  }
  if (file.size > UPLOAD_MAX_BYTES)
    return `Videos must be ${UPLOAD_MAX_MB} MB or smaller`;
  return null;
}
