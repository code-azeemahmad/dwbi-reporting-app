"use client";

import {
  ImagePlus,
  Loader2,
  RotateCcw,
  Trash2,
  TriangleAlert,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { api, errorMessage } from "@/lib/api-client";
import { formatBytes } from "@/lib/labels";

import {
  ACCEPTED_IMAGE_TYPES,
  MAX_IMAGES,
  uploadImage,
  validateImageFile,
} from "./upload";

export type UploadState = "uploading" | "done" | "error";

export interface UploadItem {
  key: string;
  file: File;
  previewUrl: string;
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

/**
 * Multi-image picker that uploads each file immediately (with progress) and reports the
 * verified upload ids. Callers must not submit while `pending` or `failed` is non-zero.
 */
export function ImageUploader({
  items,
  onChange,
  maxImages = MAX_IMAGES,
  disabled = false,
}: {
  items: UploadItem[];
  onChange: (update: (prev: UploadItem[]) => UploadItem[]) => void;
  maxImages?: number;
  disabled?: boolean;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [rejected, setRejected] = useState<string | null>(null);
  const itemsRef = useRef(items);
  useEffect(() => {
    itemsRef.current = items;
  }, [items]);

  useEffect(
    () => () =>
      itemsRef.current.forEach((i) => URL.revokeObjectURL(i.previewUrl)),
    [],
  );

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

  const addFiles = (files: FileList | null) => {
    setRejected(null);
    if (!files) return;
    const room = maxImages - items.length;
    const accepted: UploadItem[] = [];
    const problems: string[] = [];
    for (const file of Array.from(files)) {
      const problem = validateImageFile(file);
      if (problem) problems.push(`${file.name}: ${problem}`);
      else if (accepted.length >= room)
        problems.push(`${file.name}: at most ${maxImages} images`);
      else
        accepted.push({
          key: `${file.name}-${file.size}-${crypto.randomUUID()}`,
          file,
          previewUrl: URL.createObjectURL(file),
          state: "uploading",
          progress: 0,
        });
    }
    if (problems.length) setRejected(problems.join(" · "));
    onChange((prev) => [...prev, ...accepted]);
    accepted.forEach(start);
    if (inputRef.current) inputRef.current.value = "";
  };

  const remove = (item: UploadItem) => {
    URL.revokeObjectURL(item.previewUrl);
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
        onChange={(e) => addFiles(e.target.files)}
        disabled={disabled || items.length >= maxImages}
      />
      <Button
        type="button"
        variant="outline"
        onClick={() => inputRef.current?.click()}
        disabled={disabled || items.length >= maxImages}
      >
        <ImagePlus aria-hidden /> Add photos
      </Button>
      <p className="text-xs text-muted-foreground">
        JPEG, PNG or WebP · up to 10 MB each · {items.length}/{maxImages} added
      </p>
      {rejected && (
        <p role="alert" className="text-sm text-destructive">
          {rejected}
        </p>
      )}
      {items.length > 0 && (
        <ul
          className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4"
          aria-label="Selected photos"
        >
          {items.map((item) => (
            <li
              key={item.key}
              className="overflow-hidden rounded-lg border bg-card"
            >
              {/* eslint-disable-next-line @next/next/no-img-element -- local object URL preview */}
              <img
                src={item.previewUrl}
                alt={`Preview of ${item.file.name}`}
                className="aspect-video w-full object-cover"
              />
              <div className="space-y-1 p-2 text-xs">
                <p className="truncate font-medium" title={item.file.name}>
                  {item.file.name}
                </p>
                <p className="text-muted-foreground">
                  {formatBytes(item.file.size)}
                </p>
                {item.state === "uploading" && (
                  <div className="flex items-center gap-2" role="status">
                    <Loader2 aria-hidden className="size-3 animate-spin" />
                    <progress
                      className="h-1.5 flex-1 accent-primary"
                      max={100}
                      value={item.progress}
                      aria-label={`Uploading ${item.file.name}`}
                    />
                    <span className="tabular-nums">{item.progress}%</span>
                  </div>
                )}
                {item.state === "done" && (
                  <p className="font-medium text-[var(--tone-success-fg)]">
                    Uploaded
                  </p>
                )}
                {item.state === "error" && (
                  <p className="flex items-start gap-1 text-destructive">
                    <TriangleAlert
                      aria-hidden
                      className="mt-0.5 size-3 shrink-0"
                    />{" "}
                    {item.error}
                  </p>
                )}
                <div className="flex gap-1">
                  {item.state === "error" && (
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      onClick={() => start(item)}
                    >
                      <RotateCcw aria-hidden /> Retry
                    </Button>
                  )}
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={() => remove(item)}
                    aria-label={`Remove ${item.file.name}`}
                  >
                    <Trash2 aria-hidden /> Remove
                  </Button>
                </div>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
