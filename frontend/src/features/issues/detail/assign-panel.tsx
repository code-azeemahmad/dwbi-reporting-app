"use client";

import { Loader2, UserPlus } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/native-select";
import { Textarea } from "@/components/ui/textarea";
import { errorMessage } from "@/lib/api-client";
import type { IssueDetail } from "@/types/api";

import { useAssignIssue, useMaintenanceStaff } from "../api";

export function AssignPanel({ issue }: { issue: IssueDetail }) {
  const staff = useMaintenanceStaff(
    issue.department.id,
    issue.permissions.can_assign,
  );
  const assign = useAssignIssue(issue.id);
  const [assignee, setAssignee] = useState("");
  const [notes, setNotes] = useState("");
  if (!issue.permissions.can_assign) return null;
  const options =
    staff.data?.filter((s) => s.id !== issue.current_assignee?.id) ?? [];

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">
          {issue.current_assignee ? "Reassign" : "Assign maintenance staff"}
        </CardTitle>
      </CardHeader>
      <CardContent>
        <form
          className="space-y-3"
          onSubmit={(e) => {
            e.preventDefault();
            if (!assignee) return;
            assign.mutate(
              { assigned_to: assignee, notes: notes.trim() || undefined },
              {
                onSuccess: () => {
                  toast.success("Issue assigned");
                  setAssignee("");
                  setNotes("");
                },
              },
            );
          }}
        >
          <div className="space-y-2">
            <Label htmlFor="assignee">Staff member</Label>
            <NativeSelect
              id="assignee"
              value={assignee}
              onChange={(e) => setAssignee(e.target.value)}
              disabled={staff.isPending}
            >
              <option value="">
                {staff.isPending
                  ? "Loading…"
                  : options.length
                    ? "Select staff"
                    : "No maintenance staff available"}
              </option>
              {options.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.full_name}
                </option>
              ))}
            </NativeSelect>
          </div>
          <div className="space-y-2">
            <Label htmlFor="assign-notes">Instructions (optional)</Label>
            <Textarea
              id="assign-notes"
              rows={2}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
            />
          </div>
          {assign.isError && (
            <p role="alert" className="text-sm text-destructive">
              {errorMessage(assign.error)}
            </p>
          )}
          <Button type="submit" disabled={!assignee || assign.isPending}>
            {assign.isPending ? (
              <Loader2 className="animate-spin" aria-hidden />
            ) : (
              <UserPlus aria-hidden />
            )}
            Assign
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}
