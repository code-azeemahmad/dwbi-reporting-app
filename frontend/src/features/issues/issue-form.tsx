"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Loader2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import { toast } from "sonner";

import { SectionCard } from "@/components/shared/section-card";
import { ErrorState, LoadingRows } from "@/components/shared/states";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/native-select";
import { Textarea } from "@/components/ui/textarea";
import { useMe } from "@/features/auth/api";
import { Microphone } from "@/features/voice/microphone";
import { appendSpoken } from "@/features/voice/recognition";
import { useCategories } from "@/features/organization/api";
import { errorMessage } from "@/lib/api-client";
import { PRIORITIES, PRIORITY_LABELS } from "@/lib/labels";
import { departmentsWith, REPORTER_ROLES } from "@/lib/roles";

import { useCreateIssue } from "./api";
import { fillFromTemplate, isTemplateText } from "./category-template";
import { ImageUploader, summarize, type UploadItem } from "./image-uploader";
import {
  issueFormSchema,
  toPayload,
  type IssueFormValues,
} from "./issue-form-schema";
import { LocationFields } from "./location-fields";
import { ReportCard } from "./report-card";
import { useReportFill } from "./use-report-fill";

function submitBlocker(pending: number, failed: number): string | null {
  if (pending > 0)
    return `Wait for ${pending} file${pending > 1 ? "s" : ""} to finish uploading.`;
  if (failed > 0) return "Retry or remove the files that failed to upload.";
  return null;
}

function FilledMark({ show }: { show: boolean }) {
  if (!show) return null;
  return (
    <span className="rounded-full bg-accent px-2 py-0.5 text-xs font-medium text-accent-foreground">
      From your report
    </span>
  );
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
  const { register, setValue, getValues, formState, control } = form;
  const errors = formState.errors;
  const isFinancial = useWatch({ control, name: "is_financial" });
  const [categoryId, title, description] = useWatch({
    control,
    name: ["category_id", "title", "description"],
  });
  const categoryOf = (id: string) => categories.data?.find((c) => c.id === id);
  const selected = categoryOf(categoryId);
  const usingTemplate =
    !!selected &&
    (isTemplateText(title, selected.template_title) ||
      isTemplateText(description, selected.template_description));

  // Swap in the new category's ready-made text, keeping anything the reporter wrote.
  const applyCategory = (previousId: string, id: string) => {
    const previous = categoryOf(previousId);
    const next = categoryOf(id);
    setValue("is_financial", !!next?.is_financial);
    const options = {
      shouldDirty: true,
      shouldValidate: formState.isSubmitted,
    };
    setValue(
      "title",
      fillFromTemplate(
        getValues("title"),
        previous?.template_title ?? null,
        next?.template_title ?? null,
      ),
      options,
    );
    setValue(
      "description",
      fillFromTemplate(
        getValues("description"),
        previous?.template_description ?? null,
        next?.template_description ?? null,
      ),
      options,
    );
  };

  const categoryField = register("category_id");
  const report = useReportFill(form, categories.data);
  const speakDescription = (said: string) => {
    const text = appendSpoken(getValues("description"), said);
    setValue("description", text, {
      shouldDirty: true,
      shouldValidate: formState.isSubmitted,
    });
  };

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
    <div className="space-y-6">
      <ReportCard
        onDraft={report.fill}
        onPlace={report.choosePlace}
        disabled={create.isPending}
      />
      <form onSubmit={onSubmit} noValidate className="space-y-6">
        <SectionCard
          step={1}
          title="What is the problem?"
          bodyClassName="space-y-4"
        >
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-2">
              <div className="flex flex-wrap items-center gap-2">
                <Label htmlFor="category_id">Category</Label>
                <FilledMark show={report.isFilled("category_id")} />
              </div>
              <NativeSelect
                id="category_id"
                aria-invalid={!!errors.category_id}
                aria-describedby="category_id-error"
                {...categoryField}
                onChange={async (e) => {
                  const previousId = getValues("category_id");
                  await categoryField.onChange(e);
                  applyCategory(previousId, e.target.value);
                }}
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
              <div className="flex flex-wrap items-center gap-2">
                <Label htmlFor="priority">Priority</Label>
                <FilledMark show={report.isFilled("priority")} />
              </div>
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
            <div className="flex flex-wrap items-center gap-2">
              <Label htmlFor="title">Title</Label>
              <FilledMark show={report.isFilled("title")} />
            </div>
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
            <div className="flex flex-wrap items-center gap-2">
              <Label htmlFor="description">Description</Label>
              <FilledMark show={report.isFilled("description")} />
            </div>
            <Textarea
              id="description"
              rows={5}
              placeholder="What is wrong, since when, and any safety concerns"
              aria-invalid={!!errors.description}
              aria-describedby="description-error description-template-hint"
              {...register("description")}
            />
            <Microphone
              label="more details"
              onPhrase={speakDescription}
              disabled={create.isPending}
            />
            {usingTemplate && (
              <p
                id="description-template-hint"
                className="text-sm text-muted-foreground"
              >
                Ready-made text for {selected.name}. Edit it to add details, or
                keep it and just choose the location and add photos.
              </p>
            )}
            {errors.description && (
              <p id="description-error" className="text-sm text-destructive">
                {errors.description.message}
              </p>
            )}
          </div>
        </SectionCard>

        <SectionCard
          step={2}
          title="Where is it?"
          description={
            isFinancial
              ? "Financial requests can be department-wide; location is optional."
              : "Pick the building first; floors and rooms follow."
          }
          action={<FilledMark show={report.isPlaceFilled} />}
        >
          <LocationFields
            form={form}
            departments={departments}
            optional={isFinancial}
          />
        </SectionCard>

        {isFinancial && (
          <SectionCard
            step={3}
            title="Financial details"
            description="Financial requests are approved by the chairman."
            bodyClassName="grid gap-4 sm:grid-cols-2"
          >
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
          </SectionCard>
        )}

        <SectionCard
          step={isFinancial ? 4 : 3}
          title="Photos and videos (optional)"
          description={
            "They show your chairman the problem. Only you, the chairman, administrators and the maintenance officer who gets the issue can see them." +
            (isFinancial
              ? " An issue holds 3 files in all: leave room if you will add a PDF quotation."
              : "")
          }
        >
          <ImageUploader
            items={uploads}
            onChange={setUploads}
            disabled={create.isPending}
          />
        </SectionCard>

        {create.isError && (
          <Alert variant="destructive">
            <AlertDescription>{errorMessage(create.error)}</AlertDescription>
          </Alert>
        )}
        <div className="sticky bottom-0 z-10 -mx-4 flex flex-wrap items-center gap-2 border-t bg-background/95 px-4 pt-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] backdrop-blur sm:static sm:mx-0 sm:justify-end sm:border-0 sm:bg-transparent sm:p-0 sm:backdrop-blur-none">
          {blocker && (
            <p
              role="status"
              className="text-sm text-muted-foreground max-sm:w-full sm:mr-auto"
            >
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
          <Button
            type="submit"
            className="max-sm:flex-1"
            disabled={create.isPending || !!blocker}
          >
            {create.isPending && (
              <Loader2 className="animate-spin" aria-hidden />
            )}
            Submit issue
          </Button>
        </div>
      </form>
    </div>
  );
}
