"use client";

import { ImageOff, Loader2, Play, Trash2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import {
  EmptyState,
  ErrorState,
  LoadingRows,
} from "@/components/shared/states";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from "@/components/ui/dialog";
import { errorMessage, resolveAssetUrl } from "@/lib/api-client";
import { formatDateTime } from "@/lib/labels";
import type { IssueDetail, IssueImage } from "@/types/api";

import { useAttachImages, useDeleteImage, useIssueImages } from "../api";
import { ImageUploader, summarize, type UploadItem } from "../image-uploader";
import { isVideoType, MAX_FILES } from "../upload";

const imageSrc = (url: string) => resolveAssetUrl(url);

/** A photo, or a video's first frame. "#t" makes iPhones show that frame. */
function Thumbnail({ image, url }: { image: IssueImage; url: string }) {
  const by = `${image.original_filename} uploaded by ${image.uploaded_by.full_name}`;
  if (!isVideoType(image.content_type))
    return (
      // eslint-disable-next-line @next/next/no-img-element -- short-lived signed URL
      <img
        src={imageSrc(url)}
        alt={`Photo ${by}`}
        className="aspect-video w-full object-cover"
        loading="lazy"
      />
    );
  return (
    <span className="relative block">
      <video
        src={`${imageSrc(url)}#t=0.001`}
        muted
        playsInline
        preload="metadata"
        className="aspect-video w-full bg-black object-cover"
      />
      <span className="absolute inset-0 flex items-center justify-center">
        <Play
          aria-hidden
          className="size-10 rounded-full bg-black/60 p-2 text-white"
        />
      </span>
      <span className="sr-only">Play video {by}</span>
    </span>
  );
}

/** Tile for a photo or video whose stored file is missing; it can still be removed. */
function UnavailablePhoto({ image }: { image: IssueImage }) {
  return (
    <div
      role="img"
      aria-label={`${image.original_filename} is unavailable`}
      className="flex aspect-video w-full flex-col items-center justify-center gap-1 bg-muted text-muted-foreground"
    >
      <ImageOff aria-hidden className="size-5" />
      <span className="text-xs">
        {isVideoType(image.content_type) ? "Video" : "Photo"} unavailable
      </span>
    </div>
  );
}

function AddImages({ issue }: { issue: IssueDetail }) {
  const [items, setItems] = useState<UploadItem[]>([]);
  const attach = useAttachImages(issue.id);
  const { uploadIds, pending, failed } = summarize(items);
  // Another file can take a place while photos wait here: keep them and say so.
  const excess = attach.isPending ? 0 : items.length - issue.remaining_files;
  if (issue.remaining_files === 0 && items.length === 0)
    return (
      <p className="border-t pt-4 text-sm text-muted-foreground">
        This issue has the maximum of {MAX_FILES} files.
      </p>
    );
  return (
    <div className="space-y-3 border-t pt-4">
      <ImageUploader
        items={items}
        onChange={setItems}
        maxFiles={issue.remaining_files}
        disabled={attach.isPending}
      />
      {items.length > 0 && (
        <Button
          onClick={() =>
            attach.mutate(uploadIds, {
              onSuccess: () => {
                toast.success("Photos and videos added");
                setItems([]);
              },
            })
          }
          disabled={
            pending > 0 ||
            failed > 0 ||
            uploadIds.length === 0 ||
            excess > 0 ||
            attach.isPending
          }
        >
          {attach.isPending && <Loader2 className="animate-spin" aria-hidden />}
          Attach {uploadIds.length} file{uploadIds.length === 1 ? "" : "s"}
        </Button>
      )}
      {excess > 0 && (
        <p role="alert" className="text-sm text-destructive">
          Another file was added to this issue, which can have at most{" "}
          {MAX_FILES}. Remove {excess} to continue.
        </p>
      )}
      {attach.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(attach.error)}
        </p>
      )}
    </div>
  );
}

export function ImageGallery({
  issue,
  canDelete,
}: {
  issue: IssueDetail;
  canDelete: (image: IssueImage) => boolean;
}) {
  const images = useIssueImages(issue.id);
  const remove = useDeleteImage(issue.id);
  const [viewing, setViewing] = useState<IssueImage | null>(null);
  const [deleting, setDeleting] = useState<IssueImage | null>(null);
  const list = images.data ?? [];
  const deletingKind =
    deleting && isVideoType(deleting.content_type) ? "video" : "photo";

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">
          Photos and videos ({list.length})
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        {images.isPending ? (
          <LoadingRows rows={2} label="Loading photos and videos" />
        ) : images.error ? (
          <ErrorState error={images.error} onRetry={() => images.refetch()} />
        ) : list.length === 0 ? (
          <EmptyState icon={ImageOff} title="No photos or videos attached" />
        ) : (
          <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            {list.map((image) => (
              <li
                key={image.id}
                className="group relative overflow-hidden rounded-lg border"
              >
                {image.url === null ? (
                  <UnavailablePhoto image={image} />
                ) : (
                  <button
                    type="button"
                    className="block w-full focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:outline-none"
                    onClick={() => setViewing(image)}
                  >
                    <Thumbnail image={image} url={image.url} />
                  </button>
                )}
                {canDelete(image) && (
                  <Button
                    variant="secondary"
                    size="icon"
                    className="absolute top-2 right-2 mouse:size-8"
                    aria-label={`Remove ${image.original_filename}`}
                    onClick={() => setDeleting(image)}
                  >
                    <Trash2 aria-hidden />
                  </Button>
                )}
              </li>
            ))}
          </ul>
        )}
        {issue.permissions.can_add_images && <AddImages issue={issue} />}
      </CardContent>
      <Dialog
        open={viewing !== null}
        onOpenChange={(open) => !open && setViewing(null)}
      >
        <DialogContent className="sm:max-w-4xl">
          <DialogTitle>{viewing?.original_filename}</DialogTitle>
          <DialogDescription>
            {viewing &&
              `Uploaded by ${viewing.uploaded_by.full_name} · ${formatDateTime(viewing.created_at)}`}
          </DialogDescription>
          {viewing?.url &&
            (isVideoType(viewing.content_type) ? (
              <video
                src={imageSrc(viewing.url)}
                controls
                autoPlay
                playsInline
                aria-label={viewing.original_filename}
                className="max-h-[70vh] w-full rounded-md bg-black"
              />
            ) : (
              // eslint-disable-next-line @next/next/no-img-element -- short-lived signed URL
              <img
                src={imageSrc(viewing.url)}
                alt={viewing.original_filename}
                className="max-h-[70vh] w-full rounded-md object-contain"
              />
            ))}
        </DialogContent>
      </Dialog>
      <ConfirmDialog
        open={deleting !== null}
        onOpenChange={(open) => !open && setDeleting(null)}
        title={`Remove this ${deletingKind}?`}
        description={`The ${deletingKind} will be permanently deleted.`}
        confirmLabel={`Remove ${deletingKind}`}
        destructive
        pending={remove.isPending}
        onConfirm={() =>
          deleting &&
          remove.mutate(deleting.id, {
            onSuccess: () => {
              toast.success(
                deletingKind === "video" ? "Video removed" : "Photo removed",
              );
              setDeleting(null);
            },
            onError: (error) => toast.error(errorMessage(error)),
          })
        }
      />
    </Card>
  );
}
