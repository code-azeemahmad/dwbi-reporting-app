"use client";

import { Check, Loader2, Pencil, Plus, X } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import {
  EmptyState,
  ErrorState,
  LoadingRows,
} from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { errorMessage } from "@/lib/api-client";
import { cn } from "@/lib/utils";

export interface FieldSpec {
  name: string;
  label: string;
  type?: "text" | "number" | "checkbox";
  required?: boolean;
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

function toBody(fields: FieldSpec[], values: Record<string, string>) {
  const body: Record<string, unknown> = {};
  for (const f of fields) {
    const raw = (values[f.name] ?? "").trim();
    if (f.type === "checkbox") body[f.name] = raw === "true";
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
  const [values, setValues] = useState(initial);
  const [pending, setPending] = useState(false);
  const missing = fields.some(
    (f) =>
      f.required && f.type !== "checkbox" && !(values[f.name] ?? "").trim(),
  );
  return (
    <form
      className="flex flex-col gap-2"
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
          <label key={f.name} className="flex items-center gap-2 text-sm">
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
          <Input
            key={f.name}
            aria-label={f.label}
            placeholder={f.label}
            type={f.type ?? "text"}
            value={values[f.name] ?? ""}
            onChange={(e) =>
              setValues((v) => ({ ...v, [f.name]: e.target.value }))
            }
          />
        ),
      )}
      <div className="flex gap-2">
        <Button type="submit" size="sm" disabled={missing || pending}>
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
          <Button type="button" size="sm" variant="ghost" onClick={onCancel}>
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
  disabledReason?: string;
}) {
  const [editing, setEditing] = useState<string | null>(null);
  const empty = Object.fromEntries(fields.map((f) => [f.name, ""]));

  return (
    <Card className="min-w-0">
      <CardHeader>
        <CardTitle className="text-base">{title}</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        {disabledReason ? (
          <p className="text-sm text-muted-foreground">{disabledReason}</p>
        ) : isPending ? (
          <LoadingRows rows={3} />
        ) : error ? (
          <ErrorState error={error} />
        ) : (
          <>
            {items && items.length === 0 && (
              <EmptyState title={`No ${title.toLowerCase()} yet`} />
            )}
            <ul className="space-y-1">
              {items?.map((item) =>
                editing === item.id ? (
                  <li key={item.id} className="rounded-md border p-2">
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
                      "flex items-center gap-1 rounded-md border",
                      selectedId === item.id && "border-primary bg-primary/5",
                    )}
                  >
                    <button
                      type="button"
                      className="min-w-0 flex-1 px-3 py-2 text-left text-sm focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
                      onClick={() => onSelect?.(item.id)}
                      aria-pressed={
                        onSelect ? selectedId === item.id : undefined
                      }
                      disabled={!onSelect}
                    >
                      <span
                        className={cn(
                          "block truncate font-medium",
                          !item.is_active &&
                            "text-muted-foreground line-through",
                        )}
                      >
                        {item.label}
                      </span>
                      {item.sublabel && (
                        <span className="block truncate text-xs text-muted-foreground">
                          {item.sublabel}
                        </span>
                      )}
                    </button>
                    {!item.is_active && (
                      <Badge variant="outline">Inactive</Badge>
                    )}
                    <Button
                      variant="ghost"
                      size="icon"
                      className="size-8"
                      aria-label={`Edit ${item.label}`}
                      onClick={() => setEditing(item.id)}
                    >
                      <Pencil aria-hidden />
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() =>
                        save({
                          id: item.id,
                          body: { is_active: !item.is_active },
                        }).then(
                          () =>
                            toast.success(
                              item.is_active ? "Deactivated" : "Activated",
                            ),
                          (e: unknown) => toast.error(errorMessage(e)),
                        )
                      }
                    >
                      {item.is_active ? "Deactivate" : "Activate"}
                    </Button>
                  </li>
                ),
              )}
            </ul>
            <div className="border-t pt-3">
              <p className="mb-2 text-xs font-medium text-muted-foreground uppercase">
                Add {title.toLowerCase().replace(/s$/, "")}
              </p>
              <EntityForm
                fields={fields}
                initial={empty}
                submitLabel="Add"
                onSubmit={async (values) => {
                  await save({
                    body: { ...parentBody, ...toBody(fields, values) },
                  });
                  toast.success("Added");
                }}
              />
            </div>
          </>
        )}
      </CardContent>
    </Card>
  );
}
