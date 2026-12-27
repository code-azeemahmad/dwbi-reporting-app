"use client";

import { useState } from "react";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { errorMessage } from "@/lib/api-client";
import { STATUS_LABELS, isReopen, transitionLabel } from "@/lib/labels";
import type { IssueDetail, IssueStatus } from "@/types/api";

import { useChangeStatus } from "../api";

const NEEDS_REASON: IssueStatus[] = ["rejected", "duplicate"];
const DESTRUCTIVE: IssueStatus[] = ["rejected", "duplicate"];

/** Buttons for the transitions the API says this user may perform right now. */
export function WorkflowActions({ issue }: { issue: IssueDetail }) {
  const change = useChangeStatus(issue.id);
  const [target, setTarget] = useState<IssueStatus | null>(null);
  const [reason, setReason] = useState("");
  const [duplicateOf, setDuplicateOf] = useState("");
  const transitions = issue.permissions.allowed_transitions;
  if (transitions.length === 0) return null;

  const needsReason =
    target !== null &&
    (NEEDS_REASON.includes(target) || isReopen(issue.status, target));
  const label = (t: IssueStatus) => transitionLabel(issue.status, t);
  const close = () => {
    setTarget(null);
    setReason("");
    setDuplicateOf("");
    change.reset();
  };
  const confirm = () => {
    if (!target || (needsReason && !reason.trim())) return;
    change.mutate(
      {
        status: target,
        reason: reason.trim() || undefined,
        duplicate_of_id:
          target === "duplicate" && duplicateOf.trim()
            ? duplicateOf.trim()
            : undefined,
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
            variant={DESTRUCTIVE.includes(t) ? "outline" : "default"}
            onClick={() => setTarget(t)}
          >
            {label(t)}
          </Button>
        ))}
      </div>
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
        pending={change.isPending}
        onConfirm={confirm}
      >
        <div className="space-y-3">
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
            {target === "in_progress" && (
              <p className="text-sm text-muted-foreground">
                For example, who is doing the repair. The reporter can see this.
              </p>
            )}
            {needsReason && !reason.trim() && (
              <p className="text-sm text-muted-foreground">
                {target !== null && isReopen(issue.status, target)
                  ? "Explain what is still wrong. The reason is kept in the history."
                  : "A reason is shared with the reporter."}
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
          {change.isError && (
            <p role="alert" className="text-sm text-destructive">
              {errorMessage(change.error)}
            </p>
          )}
        </div>
      </ConfirmDialog>
    </>
  );
}
