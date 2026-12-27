import { useCallback } from "react";
import { Loader2, RotateCcw, Trash2, TriangleAlert } from "lucide-react";

import { Button } from "@/components/ui/button";
import { formatBytes } from "@/lib/labels";

import type { UploadItem } from "./image-uploader";
import { isVideoType } from "./upload";

/** One selected or captured file: preview, upload progress, retry and remove. */
export function UploadTile({
  item,
  onRetry,
  onRemove,
}: {
  item: UploadItem;
  onRetry: () => void;
  onRemove: () => void;
}) {
  const { file } = item;
  // The preview URL lives as long as the element is shown. Next.js hides a page on navigation
  // and may show it again, so a URL kept with the item would be revoked by then.
  const showPreview = useCallback(
    (element: HTMLVideoElement | HTMLImageElement | null) => {
      if (!element) return;
      const url = URL.createObjectURL(file);
      element.src = url;
      return () => URL.revokeObjectURL(url);
    },
    [file],
  );
  return (
    <li className="overflow-hidden rounded-lg border bg-card">
      {isVideoType(file.type) ? (
        <video
          ref={showPreview}
          controls
          playsInline
          preload="metadata"
          aria-label={`Preview of ${file.name}`}
          className="aspect-video w-full bg-black object-contain"
        />
      ) : (
        // eslint-disable-next-line @next/next/no-img-element -- local object URL preview
        <img
          ref={showPreview}
          alt={`Preview of ${file.name}`}
          className="aspect-video w-full object-cover"
        />
      )}
      <div className="space-y-1 p-2 text-xs">
        <p className="truncate font-medium" title={file.name}>
          {file.name}
        </p>
        <p className="text-muted-foreground">{formatBytes(file.size)}</p>
        {item.state === "uploading" && (
          <div className="flex items-center gap-2" role="status">
            <Loader2 aria-hidden className="size-3 animate-spin" />
            <progress
              className="h-1.5 flex-1 accent-primary"
              max={100}
              value={item.progress}
              aria-label={`Uploading ${file.name}`}
            />
            <span className="tabular-nums">{item.progress}%</span>
          </div>
        )}
        {item.state === "done" && (
          <p className="font-medium text-[var(--tone-success-fg)]">Uploaded</p>
        )}
        {item.state === "error" && (
          <p className="flex items-start gap-1 text-destructive">
            <TriangleAlert aria-hidden className="mt-0.5 size-3 shrink-0" />{" "}
            {item.error}
          </p>
        )}
        <div className="flex gap-1">
          {item.state === "error" && (
            <Button type="button" variant="ghost" size="sm" onClick={onRetry}>
              <RotateCcw aria-hidden /> Retry
            </Button>
          )}
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={onRemove}
            aria-label={`Remove ${file.name}`}
          >
            <Trash2 aria-hidden /> Remove
          </Button>
        </div>
      </div>
    </li>
  );
}
