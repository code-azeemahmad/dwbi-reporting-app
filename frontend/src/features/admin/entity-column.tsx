"use client";

import {
  Ban,
  Check,
  Loader2,
  MoreHorizontal,
  MousePointerClick,
  Pencil,
  Plus,
  RotateCcw,
  X,
} from "lucide-react";
import { useId, useState } from "react";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { SectionCard } from "@/components/shared/section-card";
import {
  EmptyState,
  ErrorState,
  LoadingRows,
} from "@/components/shared/states";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { errorMessage } from "@/lib/api-client";
import { cn } from "@/lib/utils";

export interface FieldSpec {
  name: string;
  label: string;
  /** "list": comma- or space-separated text, sent as an array of strings. */
  type?: "text" | "number" | "checkbox" | "list" | "textarea";
  required?: boolean;
  hint?: string;
}

export interface ColumnItem {
  id: string;
  label: string;
  sublabel?: string;
  is_active: boolean;
  values: Record<string, string>;
}

type Save = (args: {
  id?: string;
  body: Record<string, unknown>;
}) => Promise<unknown>;

export function splitList(raw: string): string[] {
  return raw.split(/[\s,]+/).filter(Boolean);
}

export function toBody(fields: FieldSpec[], values: Record<string, string>) {
  const body: Record<string, unknown> = {};
  for (const f of fields) {
    const raw = (values[f.name] ?? "").trim();
    if (f.type === "checkbox") body[f.name] = raw === "true";
    else if (f.type === "list") body[f.name] = splitList(raw);
    else body[f.name] = f.type === "number" ? Number(raw) : raw || null;
  }
  return body;
}

function EntityForm({
  fields,
  initial,
  submitLabel,
  onSubmit,
  onCancel,
}: {
  fields: FieldSpec[];
  initial: Record<string, string>;
  submitLabel: string;
  onSubmit: (values: Record<string, string>) => Promise<unknown>;
  onCancel?: () => void;
}) {
  const formId = useId();
  const [values, setValues] = useState(initial);
  const [pending, setPending] = useState(false);
  const missing = fields.some(
    (f) =>
      f.required && f.type !== "checkbox" && !(values[f.name] ?? "").trim(),
  );
  return (
    <form
      className="flex flex-col gap-3"
      onSubmit={async (e) => {
        e.preventDefault();
        if (missing) return;
        setPending(true);
        try {
          await onSubmit(values);
          setValues(initial);
        } catch (error) {
          toast.error(errorMessage(error));
        } finally {
          setPending(false);
        }
      }}
    >
      {fields.map((f) =>
        f.type === "checkbox" ? (
          <label
            key={f.name}
            className="flex min-h-10 items-center gap-2 text-sm mouse:min-h-0"
          >
            <input
              type="checkbox"
              className="size-4 accent-primary"
              checked={values[f.name] === "true"}
              onChange={(e) =>
                setValues((v) => ({ ...v, [f.name]: String(e.target.checked) }))
              }
            />
            {f.label}
          </label>
        ) : (
          <div key={f.name} className="space-y-1.5">
            <Label htmlFor={`${formId}-${f.name}`} className="text-xs">
              {f.label}
            </Label>
            {f.type === "textarea" ? (
              <Textarea
                id={`${formId}-${f.name}`}
                rows={3}
                value={values[f.name] ?? ""}
                aria-describedby={
                  f.hint ? `${formId}-${f.name}-hint` : undefined
                }
                onChange={(e) =>
                  setValues((v) => ({ ...v, [f.name]: e.target.value }))
                }
              />
            ) : (
              <Input
                id={`${formId}-${f.name}`}
                type={f.type === "number" ? "number" : "text"}
                value={values[f.name] ?? ""}
                aria-describedby={
                  f.hint ? `${formId}-${f.name}-hint` : undefined
                }
                onChange={(e) =>
                  setValues((v) => ({ ...v, [f.name]: e.target.value }))
                }
              />
            )}
            {f.hint && (
              <p
                id={`${formId}-${f.name}-hint`}
                className="text-xs text-muted-foreground"
              >
                {f.hint}
              </p>
            )}
          </div>
        ),
      )}
      <div className="flex gap-2">
        <Button type="submit" disabled={missing || pending}>
          {pending ? (
            <Loader2 className="animate-spin" aria-hidden />
          ) : submitLabel === "Add" ? (
            <Plus aria-hidden />
          ) : (
            <Check aria-hidden />
          )}
          {submitLabel}
        </Button>
        {onCancel && (
          <Button type="button" variant="ghost" onClick={onCancel}>
            <X aria-hidden /> Cancel
          </Button>
        )}
      </div>
    </form>
  );
}

/** One level of the organization hierarchy: list, select, add, edit, (de)activate. */
export function EntityColumn({
  title,
  items,
  isPending,
  error,
  selectedId,
  onSelect,
  fields,
  parentBody,
  save,
  disabledReason,
}: {
  title: string;
  items: ColumnItem[] | undefined;
  isPending: boolean;
  error: unknown;
  selectedId?: string;
  onSelect?: (id: string) => void;
  fields: FieldSpec[];
  parentBody?: Record<string, unknown>;
  save: Save;
  /** When set, the column waits for a parent selection and shows this guidance. */
  disabledReason?: string;
}) {
  const [editing, setEditing] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);
  const [confirming, setConfirming] = useState<ColumnItem | null>(null);
  const [toggling, setToggling] = useState(false);
  const empty = Object.fromEntries(fields.map((f) => [f.name, ""]));
  const singular = title.toLowerCase().replace(/ies$/, "y").replace(/s$/, "");

  const setActive = async (item: ColumnItem, isActive: boolean) => {
    setToggling(true);
    try {
      await save({ id: item.id, body: { is_active: isActive } });
      toast.success(`${item.label} ${isActive ? "activated" : "deactivated"}`);
      setConfirming(null);
    } catch (e: unknown) {
      toast.error(errorMessage(e));
    } finally {
      setToggling(false);
    }
  };

  return (
    <SectionCard
      title={items && !disabledReason ? `${title} (${items.length})` : title}
      className="min-w-0"
      bodyClassName="space-y-3"
      action={
        !disabledReason && !isPending && !error && !adding ? (
          <Button variant="outline" size="sm" onClick={() => setAdding(true)}>
            <Plus aria-hidden /> Add {singular}
          </Button>
        ) : undefined
      }
    >
      {disabledReason ? (
        <EmptyState compact icon={MousePointerClick} title={disabledReason} />
      ) : isPending ? (
        <LoadingRows rows={3} />
      ) : error ? (
        <ErrorState error={error} />
      ) : (
        <>
          {adding && (
            <div className="rounded-lg border bg-muted/40 p-3">
              <EntityForm
                fields={fields}
                initial={empty}
                submitLabel="Add"
                onCancel={() => setAdding(false)}
                onSubmit={async (values) => {
                  await save({
                    body: { ...parentBody, ...toBody(fields, values) },
                  });
                  toast.success(`${title.replace(/s$/, "")} added`);
                  setAdding(false);
                }}
              />
            </div>
          )}
          {items && items.length === 0 && !adding && (
            <EmptyState compact title={`No ${title.toLowerCase()} yet`} />
          )}
          <ul className="space-y-1">
            {items?.map((item) =>
              editing === item.id ? (
                <li key={item.id} className="rounded-lg border p-3">
                  <EntityForm
                    fields={fields}
                    initial={item.values}
                    submitLabel="Save"
                    onCancel={() => setEditing(null)}
                    onSubmit={async (values) => {
                      await save({
                        id: item.id,
                        body: toBody(fields, values),
                      });
                      setEditing(null);
                      toast.success("Saved");
                    }}
                  />
                </li>
              ) : (
                <li
                  key={item.id}
                  className={cn(
                    "relative flex items-center gap-1 rounded-lg pr-1 transition-colors duration-150 ease-standard hover:bg-muted/60",
                    selectedId === item.id &&
                      "bg-accent before:absolute before:inset-y-1.5 before:left-0 before:w-0.5 before:rounded-full before:bg-primary hover:bg-accent",
                  )}
                >
                  <button
                    type="button"
                    className="min-w-0 flex-1 rounded-lg px-3 py-2.5 text-left text-sm focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:outline-none disabled:cursor-default"
                    onClick={() => onSelect?.(item.id)}
                    aria-pressed={onSelect ? selectedId === item.id : undefined}
                    disabled={!onSelect}
                  >
                    <span
                      className={cn(
                        "flex flex-wrap items-center gap-2 font-medium break-words",
                        !item.is_active && "text-muted-foreground",
                      )}
                    >
                      {item.label}
                      {!item.is_active && (
                        <span className="rounded-full border px-2 text-xs font-medium tone-muted">
                          Inactive
                        </span>
                      )}
                    </span>
                    {item.sublabel && (
                      <span className="block text-xs break-words text-muted-foreground">
                        {item.sublabel}
                      </span>
                    )}
                  </button>
                  <DropdownMenu>
                    <DropdownMenuTrigger asChild>
                      <Button
                        variant="ghost"
                        size="icon"
                        className="shrink-0 mouse:size-9"
                        aria-label={`Actions for ${item.label}`}
                      >
                        <MoreHorizontal aria-hidden />
                      </Button>
                    </DropdownMenuTrigger>
                    <DropdownMenuContent align="end">
                      <DropdownMenuItem onSelect={() => setEditing(item.id)}>
                        <Pencil aria-hidden /> Edit
                      </DropdownMenuItem>
                      {item.is_active ? (
                        <DropdownMenuItem
                          className="text-destructive focus:text-destructive"
                          onSelect={() => setConfirming(item)}
                        >
                          <Ban aria-hidden /> Deactivate…
                        </DropdownMenuItem>
                      ) : (
                        <DropdownMenuItem
                          onSelect={() => void setActive(item, true)}
                        >
                          <RotateCcw aria-hidden /> Activate
                        </DropdownMenuItem>
                      )}
                    </DropdownMenuContent>
                  </DropdownMenu>
                </li>
              ),
            )}
          </ul>
        </>
      )}
      <ConfirmDialog
        open={confirming !== null}
        onOpenChange={(open) => !open && setConfirming(null)}
        title={confirming ? `Deactivate ${confirming.label}?` : ""}
        description="It will no longer be offered in forms. Existing issues keep it, and you can activate it again at any time."
        confirmLabel="Deactivate"
        destructive
        pending={toggling}
        onConfirm={() => confirming && void setActive(confirming, false)}
      />
    </SectionCard>
  );
}
