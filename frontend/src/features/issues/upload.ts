import {
  ApiError,
  buildUrl,
  refreshSession,
  type ApiErrorBody,
} from "@/lib/api-client";
import type { UploadResult } from "@/types/api";

export const ACCEPTED_IMAGE_TYPES = [
  "image/jpeg",
  "image/png",
  "image/webp",
] as const;
export const MAX_IMAGE_BYTES = 10 * 1024 * 1024;
export const MAX_IMAGES = 10;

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

/** Upload one image with progress reporting; retries once after refreshing an expired session. */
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
  if (file.size > MAX_IMAGE_BYTES) return "Images must be 10 MB or smaller";
  return null;
}
