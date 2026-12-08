"use client";

import { ImageOff, Loader2, Trash2 } from "lucide-react";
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
import { MAX_IMAGES } from "../upload";

const imageSrc = (url: string) => resolveAssetUrl(url);

/** Tile for a photo whose stored file is missing; it can still be removed. */
function UnavailablePhoto({ image }: { image: IssueImage }) {
  return (
    <div
      role="img"
      aria-label={`Photo ${image.original_filename} is unavailable`}
      className="flex aspect-video w-full flex-col items-center justify-center gap-1 bg-muted text-muted-foreground"
    >
      <ImageOff aria-hidden className="size-5" />
      <span className="text-xs">Photo unavailable</span>
    </div>
  );
}

function AddImages({
  issue,
  existing,
}: {
  issue: IssueDetail;
  existing: number;
}) {
  const [items, setItems] = useState<UploadItem[]>([]);
  const attach = useAttachImages(issue.id);
  const { uploadIds, pending, failed } = summarize(items);
  return (
    <div className="space-y-3 border-t pt-4">
      <ImageUploader
        items={items}
        onChange={setItems}
        maxImages={MAX_IMAGES - existing}
        disabled={attach.isPending}
      />
      {items.length > 0 && (
        <Button
          onClick={() =>
            attach.mutate(uploadIds, {
              onSuccess: () => {
                toast.success("Photos added");
                setItems([]);
              },
            })
          }
          disabled={
            pending > 0 ||
            failed > 0 ||
            uploadIds.length === 0 ||
            attach.isPending
          }
        >
          {attach.isPending && <Loader2 className="animate-spin" aria-hidden />}
          Attach {uploadIds.length} photo{uploadIds.length === 1 ? "" : "s"}
        </Button>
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

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Photos ({list.length})</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        {images.isPending ? (
          <LoadingRows rows={2} label="Loading photos" />
        ) : images.error ? (
          <ErrorState error={images.error} onRetry={() => images.refetch()} />
        ) : list.length === 0 ? (
          <EmptyState icon={ImageOff} title="No photos attached" />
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
                    {/* eslint-disable-next-line @next/next/no-img-element -- short-lived signed URL */}
                    <img
                      src={imageSrc(image.url)}
                      alt={`Photo ${image.original_filename} uploaded by ${image.uploaded_by.full_name}`}
                      className="aspect-video w-full object-cover"
                      loading="lazy"
                    />
                  </button>
                )}
                {canDelete(image) && (
                  <Button
                    variant="secondary"
                    size="icon"
                    className="absolute top-2 right-2 size-8"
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
        {issue.permissions.can_add_images && (
          <AddImages issue={issue} existing={list.length} />
        )}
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
          {viewing?.url && (
            // eslint-disable-next-line @next/next/no-img-element -- short-lived signed URL
            <img
              src={imageSrc(viewing.url)}
              alt={viewing.original_filename}
              className="max-h-[70vh] w-full rounded-md object-contain"
            />
          )}
        </DialogContent>
      </Dialog>
      <ConfirmDialog
        open={deleting !== null}
        onOpenChange={(open) => !open && setDeleting(null)}
        title="Remove this photo?"
        description="The photo will be permanently deleted."
        confirmLabel="Remove photo"
        destructive
        pending={remove.isPending}
        onConfirm={() =>
          deleting &&
          remove.mutate(deleting.id, {
            onSuccess: () => {
              toast.success("Photo removed");
              setDeleting(null);
            },
            onError: (error) => toast.error(errorMessage(error)),
          })
        }
      />
    </Card>
  );
}
