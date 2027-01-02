"use client";

import { useState } from "react";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { ErrorState, LoadingRows } from "@/components/shared/states";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/native-select";
import { Textarea } from "@/components/ui/textarea";
import { errorMessage } from "@/lib/api-client";
import type { IssueDetail } from "@/types/api";

import { useAssignIssue, useMaintenanceOfficers } from "../api";

/** Choose the officer who gets the issue; also used to move it to another one. */
export function SendToMaintenanceDialog({
  issue,
  onClose,
}: {
  issue: IssueDetail;
  onClose: () => void;
}) {
  const officers = useMaintenanceOfficers(true);
  const assign = useAssignIssue(issue.id);
  const current = issue.assignment?.officer.id;
  const choices = officers.data?.filter((o) => o.id !== current) ?? [];
  const [picked, setPicked] = useState("");
  // With one officer there is nothing to choose.
  const officerId = picked || (choices.length === 1 ? choices[0].id : "");
  // The next officer needs to know the same things.
  const [instructions, setInstructions] = useState(
    issue.assignment?.instructions ?? "",
  );
  const moving = current !== undefined;

  const confirm = () => {
    const officer = choices.find((o) => o.id === officerId);
    if (!officer) return;
    assign.mutate(
      {
        officer_id: officer.id,
        instructions: instructions.trim() || undefined,
      },
      {
        onSuccess: () => {
          toast.success(`Sent to ${officer.full_name}`);
          onClose();
        },
      },
    );
  };

  return (
    <ConfirmDialog
      open
      onOpenChange={(open) => !open && onClose()}
      title={moving ? "Move to another officer?" : "Send to maintenance?"}
      description={
        moving
          ? "The current officer will no longer see this issue."
          : `The officer will see ${issue.issue_number} and can start the repair.`
      }
      confirmLabel={moving ? "Move issue" : "Send to maintenance"}
      pending={assign.isPending}
      onConfirm={confirm}
    >
      {officers.isPending ? (
        <LoadingRows rows={2} label="Loading officers" />
      ) : officers.error ? (
        <ErrorState error={officers.error} onRetry={() => officers.refetch()} />
      ) : choices.length === 0 ? (
        <p className="text-sm text-muted-foreground">
          {moving
            ? "There is no other maintenance officer."
            : "There is no maintenance officer yet. Ask a system administrator to add one, or start the work yourself."}
        </p>
      ) : (
        <div className="space-y-3">
          <div className="space-y-2">
            <Label htmlFor="officer">Maintenance officer</Label>
            <NativeSelect
              id="officer"
              value={officerId}
              onChange={(e) => setPicked(e.target.value)}
            >
              <option value="">Select officer</option>
              {choices.map((o) => (
                <option key={o.id} value={o.id}>
                  {`${o.full_name} (${o.open_jobs} open job${o.open_jobs === 1 ? "" : "s"})`}
                </option>
              ))}
            </NativeSelect>
          </div>
          <div className="space-y-2">
            <Label htmlFor="instructions">Instructions (optional)</Label>
            <Textarea
              id="instructions"
              rows={3}
              maxLength={2000}
              value={instructions}
              onChange={(e) => setInstructions(e.target.value)}
            />
            <p className="text-sm text-muted-foreground">
              Only the officer, you and administrators can read these.
            </p>
          </div>
        </div>
      )}
      {assign.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(assign.error)}
        </p>
      )}
    </ConfirmDialog>
  );
}
