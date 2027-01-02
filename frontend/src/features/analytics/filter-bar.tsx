"use client";

import { X } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/native-select";
import { PRIORITIES, PRIORITY_LABELS } from "@/lib/labels";
import { cn } from "@/lib/utils";
import type { FilterChoices } from "@/types/analytics";

import {
  matchPeriod,
  periodDates,
  PERIODS,
  type Filters,
  type Period,
  type StatePatch,
} from "./state";

export function Field({
  id,
  label,
  className,
  children,
}: {
  id: string;
  label: string;
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <div className={cn("min-w-0 space-y-1.5", className)}>
      <Label htmlFor={id} className="text-xs text-muted-foreground">
        {label}
      </Label>
      {children}
    </div>
  );
}

interface Option {
  value: string;
  label: string;
}

export function SelectField({
  id,
  label,
  all,
  value,
  options,
  onChange,
  className,
}: {
  id: string;
  label: string;
  /** Wording for "no filter"; left out when a choice is required. */
  all?: string;
  value: string | undefined;
  options: Option[];
  onChange: (value: string | undefined) => void;
  className?: string;
}) {
  return (
    <Field id={id} label={label} className={className}>
      <NativeSelect
        id={id}
        value={value ?? ""}
        onChange={(e) => onChange(e.target.value || undefined)}
      >
        {all && <option value="">{all}</option>}
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </NativeSelect>
    </Field>
  );
}

function PeriodFields({
  filters,
  choices,
  update,
}: {
  filters: Filters;
  choices: FilterChoices;
  update: (patch: StatePatch) => void;
}) {
  const [choosing, setChoosing] = useState(false);
  const { last_date } = choices;
  const period = choosing ? "custom" : matchPeriod(filters, last_date);
  const dateInput = (key: "date_from" | "date_to", label: string) => (
    <Field id={`analytics-${key}`} label={label}>
      <Input
        id={`analytics-${key}`}
        type="date"
        min={key === "date_to" ? filters.date_from : undefined}
        max={(key === "date_from" && filters.date_to) || last_date}
        value={filters[key] ?? ""}
        onChange={(e) => update({ [key]: e.target.value || undefined })}
      />
    </Field>
  );
  return (
    <>
      <SelectField
        id="analytics-period"
        label="Period"
        value={period}
        options={Object.entries(PERIODS).map(([value, label]) => ({
          value,
          label,
        }))}
        onChange={(value) => {
          const next = value as Period;
          setChoosing(next === "custom");
          if (next !== "custom") update(periodDates(next, last_date));
        }}
      />
      {period === "custom" && (
        <>
          {dateInput("date_from", "From")}
          {dateInput("date_to", "To")}
        </>
      )}
    </>
  );
}

const CLEAR: StatePatch = {
  date_from: undefined,
  date_to: undefined,
  building: undefined,
  category_id: undefined,
  priority: undefined,
  room_id: undefined,
  room_type: undefined,
};

/** One row of filters above the charts; they apply to every chart on the page. */
export function FilterBar({
  filters,
  choices,
  departments,
  departmentRequired,
  update,
}: {
  filters: Filters;
  choices: FilterChoices;
  /** Departments to choose from; empty hides the choice. */
  departments: Option[];
  /** A chairman always looks at one department, never at all of them. */
  departmentRequired: boolean;
  update: (patch: StatePatch) => void;
}) {
  const active = Object.keys(CLEAR).some((k) => filters[k as keyof Filters]);
  return (
    <div
      role="group"
      aria-label="Filters"
      className="grid grid-cols-2 items-end gap-3 rounded-xl border bg-card p-3 shadow-xs sm:grid-cols-3 sm:p-4 lg:flex lg:flex-wrap lg:*:min-w-40 lg:*:flex-1 print:hidden"
    >
      {departments.length > 0 && (
        <SelectField
          id="analytics-department"
          label="Department"
          all={departmentRequired ? undefined : "Whole university"}
          value={filters.department_id}
          options={departments}
          onChange={(department_id) => update({ department_id })}
          className="max-sm:col-span-2"
        />
      )}
      <PeriodFields filters={filters} choices={choices} update={update} />
      <SelectField
        id="analytics-building"
        label="Building"
        all="All buildings"
        value={filters.building}
        options={choices.buildings.map((b) => ({ value: b, label: b }))}
        onChange={(building) => update({ building })}
      />
      <SelectField
        id="analytics-category"
        label="Problem"
        all="All problems"
        value={filters.category_id}
        options={choices.categories.map((c) => ({
          value: c.key ?? "",
          label: c.label,
        }))}
        onChange={(category_id) => update({ category_id })}
      />
      <SelectField
        id="analytics-priority"
        label="Priority"
        all="All priorities"
        value={filters.priority}
        options={PRIORITIES.map((p) => ({
          value: p,
          label: PRIORITY_LABELS[p],
        }))}
        onChange={(priority) => update({ priority })}
      />
      {active && (
        <Button
          variant="ghost"
          className="lg:max-w-fit lg:min-w-0!"
          onClick={() => update(CLEAR)}
        >
          <X aria-hidden /> Clear
        </Button>
      )}
    </div>
  );
}
