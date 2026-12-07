"use client";

import { Loader2, Pencil } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { errorMessage } from "@/lib/api-client";
import type { IssueDetail } from "@/types/api";

import { useUpdateIssue } from "../api";

/** Reporter edits title/description until review starts (enforced by the API). */
export function EditIssueDialog({ issue }: { issue: IssueDetail }) {
  const update = useUpdateIssue(issue.id);
  const [open, setOpen] = useState(false);
  const [title, setTitle] = useState(issue.title);
  const [description, setDescription] = useState(issue.description);
  if (!issue.permissions.can_edit) return null;
  const invalid = title.trim().length < 3 || !description.trim();

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        setOpen(next);
        if (next) {
          setTitle(issue.title);
          setDescription(issue.description);
          update.reset();
        }
      }}
    >
      <DialogTrigger asChild>
        <Button variant="outline">
          <Pencil aria-hidden /> Edit
        </Button>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Edit issue</DialogTitle>
          <DialogDescription>
            You can edit your report until staff start reviewing it.
          </DialogDescription>
        </DialogHeader>
        <div className="space-y-3">
          <div className="space-y-2">
            <Label htmlFor="edit-title">Title</Label>
            <Input
              id="edit-title"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="edit-description">Description</Label>
            <Textarea
              id="edit-description"
              rows={5}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
            />
          </div>
          {update.isError && (
            <p role="alert" className="text-sm text-destructive">
              {errorMessage(update.error)}
            </p>
          )}
        </div>
        <DialogFooter>
          <Button
            variant="outline"
            onClick={() => setOpen(false)}
            disabled={update.isPending}
          >
            Cancel
          </Button>
          <Button
            disabled={invalid || update.isPending}
            onClick={() =>
              update.mutate(
                { title: title.trim(), description: description.trim() },
                {
                  onSuccess: () => {
                    toast.success("Issue updated");
                    setOpen(false);
                  },
                },
              )
            }
          >
            {update.isPending && (
              <Loader2 className="animate-spin" aria-hidden />
            )}
            Save changes
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
