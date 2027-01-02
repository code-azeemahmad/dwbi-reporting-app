"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { errorMessage } from "@/lib/api-client";
import {
  STATUS_LABELS,
  isGiveBack,
  isReopen,
  transitionLabel,
} from "@/lib/labels";
import type { IssueDetail, IssueStatus } from "@/types/api";

import { useChangeStatus, useReturnIssue } from "../api";
import { SendToMaintenanceDialog } from "./send-to-maintenance";
import { parseWorkers, WorkerCountField } from "./worker-count";

const NEEDS_REASON: IssueStatus[] = ["rejected", "duplicate"];
const DESTRUCTIVE: IssueStatus[] = ["rejected", "duplicate"];

/** Less usual ways forward, so that the main one stands out. */
const isSecondary = (from: IssueStatus, to: IssueStatus) =>
  DESTRUCTIVE.includes(to) ||
  isGiveBack(from, to) ||
  (from === "approved" && to === "in_progress");

function reasonHint(from: IssueStatus, to: IssueStatus): string {
  if (isReopen(from, to))
    return "Explain what is still wrong. The reason is kept in the history.";
  if (isGiveBack(from, to))
    return "Explain why. The reporter can see this in the history.";
  return "A reason is shared with the reporter.";
}

/** Buttons for the transitions the API says this user may perform right now. */
export function WorkflowActions({
  issue,
  asOfficer = false,
}: {
  issue: IssueDetail;
  /** Whether the viewer is the officer who has the issue. */
  asOfficer?: boolean;
}) {
  const change = useChangeStatus(issue.id);
  const giveBack = useReturnIssue(issue.id);
  const router = useRouter();
  const [target, setTarget] = useState<IssueStatus | null>(null);
  const [reason, setReason] = useState("");
  const [duplicateOf, setDuplicateOf] = useState("");
  const [workers, setWorkers] = useState("");
  const [sending, setSending] = useState(false);
  const transitions = issue.permissions.allowed_transitions;
  if (transitions.length === 0) return null;

  const needsReason =
    target !== null &&
    (NEEDS_REASON.includes(target) ||
      isReopen(issue.status, target) ||
      isGiveBack(issue.status, target));
  const returning =
    asOfficer && target !== null && isGiveBack(issue.status, target);
  const pending = change.isPending || giveBack.isPending;
  const error = change.error ?? giveBack.error;
  const needsWorkers = asOfficer && target === "in_progress";
  const workerCount = needsWorkers ? parseWorkers(workers) : undefined;
  const label = (t: IssueStatus) => transitionLabel(issue.status, t, asOfficer);
  const close = () => {
    setTarget(null);
    setReason("");
    setDuplicateOf("");
    setWorkers("");
    change.reset();
    giveBack.reset();
  };
  const confirm = () => {
    if (!target || (needsReason && !reason.trim())) return;
    if (needsWorkers && !workerCount) return;
    if (returning) {
      giveBack.mutate(reason.trim(), {
        onSuccess: () => {
          toast.success(`${issue.issue_number} is back with the chairman`);
          router.push("/issues");
        },
      });
      return;
    }
    change.mutate(
      {
        status: target,
        reason: reason.trim() || undefined,
        duplicate_of_id:
          target === "duplicate" && duplicateOf.trim()
            ? duplicateOf.trim()
            : undefined,
        worker_count: workerCount,
      },
      {
        onSuccess: () => {
          toast.success(`Issue is now ${STATUS_LABELS[target].toLowerCase()}`);
          close();
        },
      },
    );
  };

  return (
    <>
      <div className="flex flex-wrap gap-2 max-md:*:flex-1">
        {transitions.map((t) => (
          <Button
            key={t}
            variant={isSecondary(issue.status, t) ? "outline" : "default"}
            onClick={() => (t === "assigned" ? setSending(true) : setTarget(t))}
          >
            {label(t)}
          </Button>
        ))}
      </div>
      {/* Mounted only while open, so every visit starts with an empty form. */}
      {sending && (
        <SendToMaintenanceDialog
          issue={issue}
          onClose={() => setSending(false)}
        />
      )}
      <ConfirmDialog
        open={target !== null}
        onOpenChange={(open) => !open && close()}
        title={target ? `${label(target)}?` : ""}
        description={
          target
            ? `${issue.issue_number} will move from ${STATUS_LABELS[issue.status]} to ${STATUS_LABELS[target]}.`
            : ""
        }
        confirmLabel={target ? label(target) : "Confirm"}
        destructive={target !== null && DESTRUCTIVE.includes(target)}
        pending={pending}
        onConfirm={confirm}
      >
        <div className="space-y-3">
          {needsWorkers && (
            <WorkerCountField
              id="start-workers"
              value={workers}
              onChange={setWorkers}
            />
          )}
          <div className="space-y-2">
            <Label htmlFor="transition-reason">
              {needsReason ? "Reason (required)" : "Note (optional)"}
            </Label>
            <Textarea
              id="transition-reason"
              rows={3}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              aria-invalid={needsReason && !reason.trim()}
            />
            {!needsReason && (
              <p className="text-sm text-muted-foreground">
                {target === "in_progress" && !asOfficer
                  ? "For example, who is doing the repair. The reporter can see this."
                  : "The reporter can see this."}
              </p>
            )}
            {needsReason && !reason.trim() && (
              <p className="text-sm text-muted-foreground">
                {reasonHint(issue.status, target)}
              </p>
            )}
          </div>
          {target === "duplicate" && (
            <div className="space-y-2">
              <Label htmlFor="duplicate-of">Original issue ID (optional)</Label>
              <Input
                id="duplicate-of"
                value={duplicateOf}
                onChange={(e) => setDuplicateOf(e.target.value)}
                placeholder="Paste the original issue's ID"
              />
            </div>
          )}
          {error && (
            <p role="alert" className="text-sm text-destructive">
              {errorMessage(error)}
            </p>
          )}
        </div>
      </ConfirmDialog>
    </>
  );
}
