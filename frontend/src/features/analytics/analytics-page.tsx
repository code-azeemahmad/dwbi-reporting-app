"use client";

import { Printer } from "lucide-react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import type { ComponentType } from "react";

import { PageHeader } from "@/components/shared/page-header";
import { EmptyState } from "@/components/shared/states";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useMe } from "@/features/auth/api";
import { departmentsWith, hasRole } from "@/lib/roles";
import { cn } from "@/lib/utils";
import type { FilterChoices } from "@/types/analytics";
import type { Me } from "@/types/api";

import {
  useCsvDownload,
  useFilterChoices,
  useReport,
  type ReportName,
} from "./api";
import { CsvContext } from "./chart-card";
import { DataNotice } from "./data-notice";
import { FilterBar } from "./filter-bar";
import { PipelineTab } from "./pipeline-tab";
import { ReportError } from "./report-error";
import {
  ClassroomsTab,
  CostsTab,
  DepartmentsTab,
  OverviewTab,
  PerformanceTab,
  ProblemsTab,
  type ReportTabProps,
} from "./report-tabs";
import {
  describeFilters,
  parseState,
  withOwnDepartment,
  patchParams,
  tabsFor,
  type Filters,
  type StatePatch,
} from "./state";

const VIEWS: Record<ReportName, ComponentType<ReportTabProps>> = {
  overview: OverviewTab,
  departments: DepartmentsTab,
  classrooms: ClassroomsTab,
  problems: ProblemsTab,
  performance: PerformanceTab,
  costs: CostsTab,
};

function LoadingReport() {
  return (
    <div role="status" aria-label="Loading analytics" className="space-y-6">
      <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
        {Array.from({ length: 4 }, (_, i) => (
          <Skeleton key={i} className="h-24 rounded-xl" />
        ))}
      </div>
      <Skeleton className="h-72 rounded-xl" />
      <span className="sr-only">Loading analytics…</span>
    </div>
  );
}

interface ReportViewProps {
  name: ReportName;
  filters: Filters;
  choices: FilterChoices | undefined;
  onOpenDepartment?: (id: string) => void;
}

function ReportView({
  name,
  filters,
  choices,
  onOpenDepartment,
}: ReportViewProps) {
  const { data, error, isPlaceholderData, refetch } = useReport(name, filters);
  const { mutate: download } = useCsvDownload(filters);
  if (error) return <ReportError error={error} onRetry={() => refetch()} />;
  if (!data) return <LoadingReport />;
  const View = VIEWS[name];
  const active = choices && describeFilters(filters, choices);
  return (
    <CsvContext value={download}>
      <div
        aria-busy={isPlaceholderData}
        className={cn(
          "space-y-4 sm:space-y-6",
          isPlaceholderData && "opacity-60 transition-opacity",
        )}
      >
        <DataNotice meta={data.meta} />
        {(filters.date_from || filters.date_to) && (
          <p className="text-sm text-muted-foreground">
            Issues count by the day they were reported. Resolved issues, the
            backlog and repair costs count by their own dates.
          </p>
        )}
        {active && <p className="hidden text-sm print:block">{active}</p>}
        <View report={data} onOpenDepartment={onOpenDepartment} />
      </div>
    </CsvContext>
  );
}

/** Departments the user can switch between, and whether one must be chosen. */
function departmentChoice(me: Me | undefined, choices: FilterChoices) {
  if (hasRole(me, "system_admin")) {
    return {
      required: false,
      options: choices.departments.map((d) => ({
        value: d.key ?? "",
        label: d.label,
      })),
    };
  }
  const own = departmentsWith(me, "chairman");
  return {
    required: true,
    options:
      own.length > 1 ? own.map((d) => ({ value: d.id, label: d.name })) : [],
  };
}

function useAnalyticsState(me: Me | undefined) {
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const tabs = tabsFor(me);
  const { tab, filters: asked } = parseState(new URLSearchParams(params), tabs);
  const filters = withOwnDepartment(asked, me);
  const update = (patch: StatePatch) => {
    const next = patchParams(new URLSearchParams(params), patch);
    router.replace(`${pathname}?${next.toString()}`, { scroll: false });
  };
  return { tabs, tab, filters, update };
}

export function AnalyticsPage() {
  const { data: me } = useMe();
  const { tabs, tab, filters, update } = useAnalyticsState(me);
  const allowed = tabs.length > 0;
  // Comparing departments always covers all of them.
  const compares = tab === "departments";
  const departmentId = compares ? undefined : filters.department_id;
  const active: Filters = { ...filters, department_id: departmentId };
  const isAdmin = hasRole(me, "system_admin");

  if (!allowed) {
    return (
      <EmptyState
        title="Analytics is for chairmen and administrators"
        description="Your own reports are under My reports."
      />
    );
  }
  return (
    <>
      <PageHeader
        title="Analytics"
        description={
          isAdmin
            ? "Trends, problem areas and costs across the university."
            : `Trends, problem areas and costs in ${departmentsWith(
                me,
                "chairman",
              )
                .map((d) => d.name)
                .join(" and ")}.`
        }
        actions={
          <Button
            variant="outline"
            className="print:hidden"
            onClick={() => window.print()}
          >
            <Printer aria-hidden /> Print or save as PDF
          </Button>
        }
      />
      <Tabs
        value={tab}
        onValueChange={(id) => update({ tab: id as typeof tab })}
        className="space-y-4 sm:space-y-6"
      >
        <TabsList className="w-full justify-start sm:w-fit print:hidden">
          {tabs.map((t) => (
            <TabsTrigger key={t.id} value={t.id}>
              {t.label}
            </TabsTrigger>
          ))}
        </TabsList>
        <TabsContent value={tab} className="space-y-4 sm:space-y-6">
          <h2 className="sr-only">{tabs.find((t) => t.id === tab)?.label}</h2>
          {tab === "pipeline" ? (
            <PipelineTab />
          ) : (
            <FilteredReport
              me={me}
              name={tab}
              filters={active}
              update={update}
              showDepartments={!compares}
              onOpenDepartment={
                isAdmin && !departmentId
                  ? (id) => update({ department_id: id, tab: "classrooms" })
                  : undefined
              }
            />
          )}
        </TabsContent>
      </Tabs>
    </>
  );
}

function FilteredReport({
  me,
  name,
  filters,
  update,
  showDepartments,
  onOpenDepartment,
}: {
  me: Me | undefined;
  name: ReportName;
  filters: Filters;
  update: (patch: StatePatch) => void;
  showDepartments: boolean;
  onOpenDepartment?: (id: string) => void;
}) {
  const { data: choices } = useFilterChoices(filters.department_id);
  const department = choices && departmentChoice(me, choices);
  return (
    <>
      {choices && department && (
        <FilterBar
          filters={{
            ...filters,
            // A chairman of several departments starts on the one the API chose.
            department_id:
              filters.department_id ??
              (department.required
                ? (choices.departments[0]?.key ?? undefined)
                : undefined),
          }}
          choices={choices}
          departments={showDepartments ? department.options : []}
          departmentRequired={department.required}
          update={update}
        />
      )}
      <ReportView
        // Another page starts afresh: only a changed filter keeps the old charts up.
        key={name}
        name={name}
        filters={filters}
        choices={choices}
        onOpenDepartment={onOpenDepartment}
      />
    </>
  );
}
