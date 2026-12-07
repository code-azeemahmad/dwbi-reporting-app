"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Loader2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import { toast } from "sonner";

import { ErrorState, LoadingRows } from "@/components/shared/states";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/native-select";
import { Textarea } from "@/components/ui/textarea";
import { useMe } from "@/features/auth/api";
import { useCategories } from "@/features/organization/api";
import { errorMessage } from "@/lib/api-client";
import { PRIORITIES, PRIORITY_LABELS } from "@/lib/labels";
import { departmentsWith, REPORTER_ROLES } from "@/lib/roles";

import { useCreateIssue } from "./api";
import { ImageUploader, summarize, type UploadItem } from "./image-uploader";
import {
  issueFormSchema,
  toPayload,
  type IssueFormValues,
} from "./issue-form-schema";
import { LocationFields } from "./location-fields";

function submitBlocker(pending: number, failed: number): string | null {
  if (pending > 0)
    return `Wait for ${pending} photo${pending > 1 ? "s" : ""} to finish uploading.`;
  if (failed > 0) return "Retry or remove the photos that failed to upload.";
  return null;
}

export function IssueForm() {
  const router = useRouter();
  const { data: me } = useMe();
  const categories = useCategories();
  const create = useCreateIssue();
  const [uploads, setUploads] = useState<UploadItem[]>([]);
  const departments = departmentsWith(me, ...REPORTER_ROLES);

  const form = useForm<IssueFormValues>({
    resolver: zodResolver(issueFormSchema),
    defaultValues: {
      department_id: departments.length === 1 ? departments[0].id : "",
      building_id: "",
      floor_id: "",
      room_id: "",
      category_id: "",
      title: "",
      description: "",
      priority: "medium",
      is_financial: false,
      estimated_cost: "",
      requested_budget: "",
      justification: "",
    },
  });
  const { register, setValue, formState, control } = form;
  const errors = formState.errors;
  const isFinancial = useWatch({ control, name: "is_financial" });
  const financialFor = (id: string) =>
    !!categories.data?.find((c) => c.id === id)?.is_financial;

  const { uploadIds, pending, failed } = summarize(uploads);
  const blocker = submitBlocker(pending, failed);

  const onSubmit = form.handleSubmit((values) => {
    if (blocker) return;
    create.mutate(toPayload(values, uploadIds), {
      onSuccess: (issue) => {
        toast.success(`Issue ${issue.issue_number} submitted`);
        setUploads([]);
        router.push(`/issues/${issue.id}`);
      },
    });
  });

  if (categories.isPending)
    return <LoadingRows rows={6} label="Loading form" />;
  if (categories.error)
    return (
      <ErrorState
        error={categories.error}
        onRetry={() => categories.refetch()}
      />
    );
  if (departments.length === 0) {
    return (
      <Alert variant="destructive">
        <AlertDescription>
          Your account is not allowed to report issues for any department.
        </AlertDescription>
      </Alert>
    );
  }

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>What is the problem?</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor="category_id">Category</Label>
              <NativeSelect
                id="category_id"
                aria-invalid={!!errors.category_id}
                aria-describedby="category_id-error"
                {...register("category_id", {
                  onChange: (e) =>
                    setValue("is_financial", financialFor(e.target.value)),
                })}
              >
                <option value="">Select category</option>
                {categories.data.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </NativeSelect>
              {errors.category_id && (
                <p id="category_id-error" className="text-sm text-destructive">
                  {errors.category_id.message}
                </p>
              )}
            </div>
            <div className="space-y-2">
              <Label htmlFor="priority">Priority</Label>
              <NativeSelect id="priority" {...register("priority")}>
                {PRIORITIES.map((p) => (
                  <option key={p} value={p}>
                    {PRIORITY_LABELS[p]}
                  </option>
                ))}
              </NativeSelect>
            </div>
          </div>
          <div className="space-y-2">
            <Label htmlFor="title">Title</Label>
            <Input
              id="title"
              placeholder="e.g. Ceiling fan not working"
              aria-invalid={!!errors.title}
              aria-describedby="title-error"
              {...register("title")}
            />
            {errors.title && (
              <p id="title-error" className="text-sm text-destructive">
                {errors.title.message}
              </p>
            )}
          </div>
          <div className="space-y-2">
            <Label htmlFor="description">Description</Label>
            <Textarea
              id="description"
              rows={5}
              placeholder="What is wrong, since when, and any safety concerns"
              aria-invalid={!!errors.description}
              aria-describedby="description-error"
              {...register("description")}
            />
            {errors.description && (
              <p id="description-error" className="text-sm text-destructive">
                {errors.description.message}
              </p>
            )}
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Where is it?</CardTitle>
          {isFinancial && (
            <CardDescription>
              Financial requests can be department-wide; location is optional.
            </CardDescription>
          )}
        </CardHeader>
        <CardContent>
          <LocationFields
            form={form}
            departments={departments}
            optional={isFinancial}
          />
        </CardContent>
      </Card>

      {isFinancial && (
        <Card>
          <CardHeader>
            <CardTitle>Financial details</CardTitle>
            <CardDescription>
              Financial requests are approved by the chairman.
            </CardDescription>
          </CardHeader>
          <CardContent className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor="estimated_cost">Estimated cost</Label>
              <Input
                id="estimated_cost"
                inputMode="decimal"
                aria-invalid={!!errors.estimated_cost}
                {...register("estimated_cost")}
              />
              {errors.estimated_cost && (
                <p className="text-sm text-destructive">
                  {errors.estimated_cost.message}
                </p>
              )}
            </div>
            <div className="space-y-2">
              <Label htmlFor="requested_budget">Requested budget</Label>
              <Input
                id="requested_budget"
                inputMode="decimal"
                aria-invalid={!!errors.requested_budget}
                {...register("requested_budget")}
              />
              {errors.requested_budget && (
                <p className="text-sm text-destructive">
                  {errors.requested_budget.message}
                </p>
              )}
            </div>
            <div className="space-y-2 sm:col-span-2">
              <Label htmlFor="justification">Justification</Label>
              <Textarea
                id="justification"
                rows={3}
                {...register("justification")}
              />
            </div>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Photos</CardTitle>
          <CardDescription>
            Photos help staff assess the problem. They are only visible to
            authorised staff.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <ImageUploader
            items={uploads}
            onChange={setUploads}
            disabled={create.isPending}
          />
        </CardContent>
      </Card>

      {create.isError && (
        <Alert variant="destructive">
          <AlertDescription>{errorMessage(create.error)}</AlertDescription>
        </Alert>
      )}
      <div className="flex flex-col-reverse gap-2 sm:flex-row sm:items-center sm:justify-end">
        {blocker && (
          <p role="status" className="text-sm text-muted-foreground sm:mr-auto">
            {blocker}
          </p>
        )}
        <Button
          type="button"
          variant="outline"
          onClick={() => router.back()}
          disabled={create.isPending}
        >
          Cancel
        </Button>
        <Button type="submit" disabled={create.isPending || !!blocker}>
          {create.isPending && <Loader2 className="animate-spin" aria-hidden />}
          Submit issue
        </Button>
      </div>
    </form>
  );
}
