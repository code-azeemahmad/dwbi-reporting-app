"use client";

import { Loader2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { DescriptionList } from "@/components/shared/description-list";
import { SectionCard } from "@/components/shared/section-card";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { errorMessage } from "@/lib/api-client";
import { formatDateTime } from "@/lib/labels";
import type { Assignment, IssueDetail } from "@/types/api";

import { useUpdateProgress } from "../api";
import { SendToMaintenanceDialog } from "./send-to-maintenance";
import { parseWorkers, WorkerCountField } from "./worker-count";

/** The officer changes the number of workers and tells the chairman how it goes. */
function ProgressForm({ issue, count }: { issue: IssueDetail; count: number }) {
  const update = useUpdateProgress(issue.id);
  const [workers, setWorkers] = useState(String(count));
  const [note, setNote] = useState("");
  const parsed = parseWorkers(workers);
  const nothingNew = parsed === count && !note.trim();
  return (
    <form
      className="space-y-3 border-t pt-4"
      onSubmit={(e) => {
        e.preventDefault();
        if (!parsed || nothingNew) return;
        update.mutate(
          { worker_count: parsed, note: note.trim() || undefined },
          {
            onSuccess: () => {
              setNote("");
              toast.success("The chairman has been told");
            },
          },
        );
      }}
    >
      <WorkerCountField
        id="progress-workers"
        value={workers}
        onChange={setWorkers}
      />
      <div className="space-y-2">
        <Label htmlFor="progress-note">Progress note (optional)</Label>
        <Textarea
          id="progress-note"
          rows={3}
          maxLength={5000}
          value={note}
          onChange={(e) => setNote(e.target.value)}
        />
        <p className="text-sm text-muted-foreground">
          Appears in the discussion, for the chairman only.
        </p>
      </div>
      <Button
        type="submit"
        className="w-full"
        disabled={!parsed || nothingNew || update.isPending}
      >
        {update.isPending && <Loader2 className="animate-spin" aria-hidden />}
        Send update
      </Button>
      {update.isError && (
        <p role="alert" className="text-sm text-destructive">
          {errorMessage(update.error)}
        </p>
      )}
    </form>
  );
}

export function MaintenanceCard({
  issue,
  assignment,
}: {
  issue: IssueDetail;
  assignment: Assignment;
}) {
  const [moving, setMoving] = useState(false);
  const { worker_count, started_at, instructions } = assignment;
  const items = [
    { label: "Officer", value: assignment.officer.full_name },
    { label: "Workers", value: worker_count ?? "Not allocated yet" },
    { label: "Sent", value: formatDateTime(assignment.assigned_at) },
    ...(started_at
      ? [{ label: "Work started", value: formatDateTime(started_at) }]
      : []),
  ];
  return (
    <SectionCard
      title="Maintenance"
      bodyClassName="space-y-4"
      action={
        issue.permissions.can_assign ? (
          <Button variant="ghost" size="sm" onClick={() => setMoving(true)}>
            Change officer
          </Button>
        ) : undefined
      }
    >
      {!assignment.officer_available && issue.permissions.can_assign && (
        <p role="status" className="text-sm text-destructive">
          This officer is no longer available. Choose another one.
        </p>
      )}
      <DescriptionList
        items={items}
        className="grid-cols-2 lg:grid-cols-1 xl:grid-cols-2"
      />
      {instructions && (
        <div>
          <p className="text-xs font-medium text-muted-foreground">
            Instructions from the chairman
          </p>
          <p className="mt-0.5 text-sm whitespace-pre-wrap">{instructions}</p>
        </div>
      )}
      {issue.permissions.can_update_workers && worker_count !== null && (
        // A new count from elsewhere starts the form afresh.
        <ProgressForm key={worker_count} issue={issue} count={worker_count} />
      )}
      {moving && (
        <SendToMaintenanceDialog
          issue={issue}
          onClose={() => setMoving(false)}
        />
      )}
    </SectionCard>
  );
}
