"use client";

import { Camera, ImagePlus } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { api, errorMessage } from "@/lib/api-client";
import { UPLOAD_MAX_MB } from "@/lib/config";

import { CameraDialog } from "./camera-dialog";
import {
  ACCEPTED_IMAGE_TYPES,
  MAX_FILES,
  uploadImage,
  validateCapture,
  validateImageFile,
} from "./upload";
import { UploadTile } from "./upload-tile";

export type UploadState = "uploading" | "done" | "error";

export interface UploadItem {
  key: string;
  file: File;
  state: UploadState;
  progress: number;
  uploadId?: string;
  error?: string;
}

export interface UploaderSummary {
  uploadIds: string[];
  pending: number;
  failed: number;
}

export function summarize(items: UploadItem[]): UploaderSummary {
  return {
    uploadIds: items
      .filter((i) => i.state === "done" && i.uploadId)
      .map((i) => i.uploadId!),
    pending: items.filter((i) => i.state === "uploading").length,
    failed: items.filter((i) => i.state === "error").length,
  };
}

/** Upload progress in words, shown on the camera screen. */
export function describeUploads(items: UploadItem[]): string {
  const { uploadIds, pending, failed } = summarize(items);
  return [
    pending > 0 && `${pending} uploading`,
    uploadIds.length > 0 && `${uploadIds.length} uploaded`,
    failed > 0 && `${failed} failed: tap Done to retry`,
  ]
    .filter(Boolean)
    .join(" · ");
}

const limitNote = (room: number) =>
  room < MAX_FILES
    ? `only ${room} can be added`
    : `at most ${MAX_FILES} files per issue`;

/**
 * Photo picker and in-app camera. Each file uploads immediately (with progress), and the
 * verified upload ids are reported. Callers must not submit while `pending` or `failed` is non-zero.
 */
export function ImageUploader({
  items,
  onChange,
  maxFiles = MAX_FILES,
  disabled = false,
}: {
  items: UploadItem[];
  onChange: (update: (prev: UploadItem[]) => UploadItem[]) => void;
  maxFiles?: number;
  disabled?: boolean;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [rejected, setRejected] = useState<string | null>(null);
  const [cameraOpen, setCameraOpen] = useState(false);
  const full = disabled || items.length >= maxFiles;
  // Counts at once, before React renders: two captures can finish between renders.
  const countRef = useRef(items.length);
  useEffect(() => {
    countRef.current = items.length;
  }, [items]);

  // Captures have no copy on the phone, so a reload would lose them for good.
  const attached = items.length > 0;
  useEffect(() => {
    if (!attached) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [attached]);

  // Next.js keeps a hidden page's state: do not turn the camera on again when it returns.
  useEffect(() => () => setCameraOpen(false), []);

  const patch = (key: string, changes: Partial<UploadItem>) =>
    onChange((prev) =>
      prev.map((i) => (i.key === key ? { ...i, ...changes } : i)),
    );

  const start = (item: UploadItem) => {
    patch(item.key, { state: "uploading", progress: 0, error: undefined });
    uploadImage(item.file, (progress) => patch(item.key, { progress }))
      .then((result) =>
        patch(item.key, { state: "done", progress: 100, uploadId: result.id }),
      )
      .catch((error: unknown) =>
        patch(item.key, { state: "error", error: errorMessage(error) }),
      );
  };

  const addFiles = (files: File[], check: (file: File) => string | null) => {
    const room = maxFiles - countRef.current;
    const accepted: UploadItem[] = [];
    const problems: string[] = [];
    for (const file of files) {
      const problem = check(file);
      if (problem) problems.push(`${file.name}: ${problem}`);
      else if (accepted.length >= room)
        problems.push(`${file.name}: not added, ${limitNote(maxFiles)}`);
      else
        accepted.push({
          key: `${file.name}-${file.size}-${crypto.randomUUID()}`,
          file,
          state: "uploading",
          progress: 0,
        });
    }
    countRef.current += accepted.length;
    setRejected(problems.length ? problems.join(" · ") : null);
    onChange((prev) => [...prev, ...accepted]);
    accepted.forEach(start);
  };

  const pickFiles = (input: HTMLInputElement) => {
    addFiles(Array.from(input.files ?? []), validateImageFile);
    input.value = "";
  };

  const remove = (item: UploadItem) => {
    onChange((prev) => prev.filter((i) => i.key !== item.key));
    if (item.uploadId)
      void api.delete(`/uploads/${item.uploadId}`).catch(() => undefined);
  };

  return (
    <div className="space-y-3">
      <input
        ref={inputRef}
        id="image-input"
        type="file"
        multiple
        accept={ACCEPTED_IMAGE_TYPES.join(",")}
        className="sr-only"
        onChange={(e) => pickFiles(e.target)}
        disabled={full}
      />
      <div className="flex flex-wrap gap-2">
        <Button
          type="button"
          variant="outline"
          onClick={() => inputRef.current?.click()}
          disabled={full}
        >
          <ImagePlus aria-hidden /> Add photos
        </Button>
        <Button
          type="button"
          variant="outline"
          onClick={() => setCameraOpen(true)}
          disabled={full}
        >
          <Camera aria-hidden /> Add instant photo
        </Button>
      </div>
      <p className="text-xs text-muted-foreground">
        Instant photo: tap for a photo, hold for a video up to 15 seconds. Not
        saved on your phone.
      </p>
      <p className="text-xs text-muted-foreground">
        JPEG, PNG or WebP · up to {UPLOAD_MAX_MB} MB each · at most {MAX_FILES}{" "}
        files per issue · {items.length}/{maxFiles} added
      </p>
      <CameraDialog
        open={cameraOpen}
        onOpenChange={setCameraOpen}
        remaining={maxFiles - items.length}
        status={[rejected, describeUploads(items)].filter(Boolean).join(" · ")}
        onCapture={(file) => addFiles([file], validateCapture)}
      />
      {rejected && (
        <p role="alert" className="text-sm text-destructive">
          {rejected}
        </p>
      )}
      {items.length > 0 && (
        <ul
          className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4"
          aria-label="Selected photos and videos"
        >
          {items.map((item) => (
            <UploadTile
              key={item.key}
              item={item}
              onRetry={() => start(item)}
              onRemove={() => remove(item)}
            />
          ))}
        </ul>
      )}
    </div>
  );
}
