"use client";

import { Download, FileText, Loader2, Trash2, Upload } from "lucide-react";
import { useRef, useState } from "react";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { SectionCard } from "@/components/shared/section-card";
import {
  EmptyState,
  ErrorState,
  LoadingRows,
} from "@/components/shared/states";
import { Button } from "@/components/ui/button";
import { errorMessage, resolveAssetUrl } from "@/lib/api-client";
import { UPLOAD_MAX_MB } from "@/lib/config";
import { formatBytes, formatDateTime } from "@/lib/labels";
import type { IssueDetail, IssueDocument } from "@/types/api";

import { useAddDocument, useDeleteDocument, useIssueDocuments } from "../api";
import { pdfProblem } from "../documents";
import { MAX_FILES } from "../upload";

interface DocumentsProps {
  issue: IssueDetail;
  canDelete: (document: IssueDocument) => boolean;
}

/** Supporting PDFs (quotations, invoices). Shown on financial requests only. */
export function Documents({ issue, canDelete }: DocumentsProps) {
  const isFinancial = issue.category.is_financial;
  const documents = useIssueDocuments(issue.id, isFinancial);
  const add = useAddDocument(issue.id);
  const remove = useDeleteDocument(issue.id);
  const input = useRef<HTMLInputElement>(null);
  const [deleting, setDeleting] = useState<IssueDocument | null>(null);
  if (!isFinancial) return null;

  const count = documents.data?.length ?? 0;
  const canAdd =
    issue.permissions.can_add_documents && issue.remaining_files > 0;

  const upload = (file: File | undefined) => {
    if (!file) return;
    const problem = pdfProblem(file);
    if (problem) {
      toast.error(problem);
      return;
    }
    add.mutate(file, {
      onSuccess: () => toast.success(`${file.name} added`),
      onError: (error) => toast.error(errorMessage(error)),
    });
  };

  return (
    <SectionCard
      title="Supporting documents"
      description={`Quotations or invoices as PDF, up to ${UPLOAD_MAX_MB} MB each. An issue can have at most ${MAX_FILES} files, including photos and videos.`}
      action={
        canAdd && (
          <>
            <input
              ref={input}
              id="document-input"
              type="file"
              accept="application/pdf,.pdf"
              className="sr-only"
              tabIndex={-1}
              aria-hidden
              onChange={(e) => {
                upload(e.target.files?.[0]);
                e.target.value = "";
              }}
            />
            <Button
              variant="outline"
              size="sm"
              disabled={add.isPending}
              onClick={() => input.current?.click()}
            >
              {add.isPending ? (
                <Loader2 className="animate-spin" aria-hidden />
              ) : (
                <Upload aria-hidden />
              )}
              {add.isPending ? "Uploading…" : "Add PDF"}
            </Button>
          </>
        )
      }
    >
      {documents.isPending ? (
        <LoadingRows rows={2} label="Loading documents" />
      ) : documents.isError ? (
        <ErrorState
          error={documents.error}
          onRetry={() => documents.refetch()}
        />
      ) : count === 0 ? (
        <EmptyState compact icon={FileText} title="No documents attached" />
      ) : (
        <ul className="divide-y" aria-label="Supporting documents">
          {documents.data.map((doc) => (
            <li key={doc.id} className="flex items-center gap-3 py-3">
              <FileText
                aria-hidden
                className="size-5 shrink-0 text-muted-foreground"
              />
              <div className="min-w-0 flex-1">
                {doc.url === null ? (
                  <p className="truncate text-sm font-medium text-muted-foreground">
                    {doc.original_filename}
                  </p>
                ) : (
                  <a
                    href={resolveAssetUrl(doc.url)}
                    download={doc.original_filename}
                    className="block truncate text-sm font-medium underline-offset-4 hover:underline"
                  >
                    {doc.original_filename}
                  </a>
                )}
                <p className="text-xs text-muted-foreground">
                  {doc.url === null ? "File unavailable · " : ""}
                  {formatBytes(doc.file_size)} · {doc.uploaded_by.full_name} ·{" "}
                  {formatDateTime(doc.created_at)}
                </p>
              </div>
              {doc.url !== null && (
                <Button variant="ghost" size="icon" asChild>
                  <a
                    href={resolveAssetUrl(doc.url)}
                    download={doc.original_filename}
                    aria-label={`Download ${doc.original_filename}`}
                  >
                    <Download aria-hidden />
                  </a>
                </Button>
              )}
              {canDelete(doc) && (
                <Button
                  variant="ghost"
                  size="icon"
                  aria-label={`Remove ${doc.original_filename}`}
                  onClick={() => setDeleting(doc)}
                >
                  <Trash2 aria-hidden />
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}
      <ConfirmDialog
        open={deleting !== null}
        onOpenChange={(open) => !open && setDeleting(null)}
        title="Remove this document?"
        description={
          deleting
            ? `${deleting.original_filename} will be permanently deleted.`
            : ""
        }
        confirmLabel="Remove document"
        destructive
        pending={remove.isPending}
        onConfirm={() =>
          deleting &&
          remove.mutate(deleting.id, {
            onSuccess: () => {
              toast.success("Document removed");
              setDeleting(null);
            },
            onError: (error) => toast.error(errorMessage(error)),
          })
        }
      />
    </SectionCard>
  );
}
