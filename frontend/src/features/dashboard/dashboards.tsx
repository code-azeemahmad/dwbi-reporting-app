"use client";

import {
  AlertTriangle,
  Building2,
  CheckCircle2,
  ClipboardList,
  Clock,
  HardHat,
  DoorOpen,
  Hourglass,
  Inbox,
  Layers,
  ListChecks,
  Tags,
  Users,
  Wrench,
} from "lucide-react";
import Link from "next/link";

import { IssueTable } from "@/components/issues/issue-table";
import { SectionCard } from "@/components/shared/section-card";
import { StatCard } from "@/components/shared/stat-card";
import {
  EmptyState,
  ErrorState,
  LoadingRows,
} from "@/components/shared/states";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { AskPanel } from "@/features/assistant/ask-panel";
import { PRIORITY_LABELS, STATUS_LABELS } from "@/lib/labels";
import { cn } from "@/lib/utils";
import type {
  AdminDashboard as AdminData,
  ChairmanDashboard as ChairmanData,
  CountItem,
  IssueListItem,
  MaintenanceDashboard as MaintenanceData,
  ManagementDashboard as ManagementData,
  TeacherDashboard as TeacherData,
} from "@/types/api";

import { useDashboard } from "./api";
import { CountBarChart, TrendChart } from "./charts";
import { WorkflowPipeline } from "./workflow-pipeline";

/** Use the app's own status/priority wording so charts match the badges. */
function withLabels(
  items: CountItem[],
  labels: Record<string, string>,
): CountItem[] {
  return items.map((i) => ({ ...i, label: labels[i.key] ?? i.label }));
}

function Loading() {
  return (
    <div role="status" aria-label="Loading dashboard" className="space-y-6">
      <div className="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
        {Array.from({ length: 4 }, (_, i) => (
          <Skeleton key={i} className="h-24 rounded-xl" />
        ))}
      </div>
      <LoadingRows rows={5} />
    </div>
  );
}

/** Metric grid. `columns` is the desktop count; mobile is always two compact columns. */
function StatGrid({
  columns = 4,
  children,
}: {
  columns?: 3 | 4;
  children: React.ReactNode;
}) {
  return (
    <div
      className={cn(
        // An odd last card spans both columns on small screens, so no row is left half-empty.
        "grid grid-cols-2 gap-3 sm:gap-4 [&>*:last-child:nth-child(odd)]:col-span-2",
        columns === 4
          ? "xl:grid-cols-4 xl:[&>*:last-child:nth-child(odd)]:col-span-1"
          : "lg:grid-cols-3 lg:[&>*:last-child:nth-child(odd)]:col-span-1",
      )}
    >
      {children}
    </div>
  );
}

function GroupHeading({ id, children }: { id: string; children: string }) {
  return (
    <h2 id={id} className="mb-3 type-overline">
      {children}
    </h2>
  );
}

function ViewAll({ href }: { href: string }) {
  return (
    <Button variant="ghost" size="sm" asChild>
      <Link href={href}>View all</Link>
    </Button>
  );
}

function IssueSection({
  title,
  issues,
  emptyText,
  emptyIcon,
  href,
  showReporter = true,
}: {
  title: string;
  issues: IssueListItem[];
  emptyText: string;
  emptyIcon?: typeof Inbox;
  href?: string;
  showReporter?: boolean;
}) {
  return (
    <SectionCard
      title={title}
      action={href && issues.length > 0 ? <ViewAll href={href} /> : undefined}
    >
      {issues.length === 0 ? (
        <EmptyState compact title={emptyText} icon={emptyIcon} />
      ) : (
        <IssueTable issues={issues} showReporter={showReporter} />
      )}
    </SectionCard>
  );
}

export function TeacherDashboard() {
  const { data, error, isPending, refetch } =
    useDashboard<TeacherData>("teacher");
  if (isPending) return <Loading />;
  if (error) return <ErrorState error={error} onRetry={() => refetch()} />;
  if (data.total === 0) {
    return (
      <EmptyState
        icon={ClipboardList}
        title="You have not reported any issues yet"
        description="Spotted a broken projector, a leak or a safety hazard? Report it and follow it here until it is fixed."
        action={
          <Button asChild>
            <Link href="/issues/new">Report an issue</Link>
          </Button>
        }
      />
    );
  }
  return (
    <div className="space-y-6">
      <StatGrid>
        <StatCard
          label="My reports"
          value={data.total}
          icon={ClipboardList}
          href="/reports"
        />
        <StatCard
          label="Waiting"
          hint="Not being worked on yet"
          value={data.pending}
          icon={Hourglass}
          tone="warning"
          href="/reports?status=submitted&status=under_review&status=approved&status=assigned"
        />
        <StatCard
          label="Being fixed"
          value={data.in_progress}
          icon={Wrench}
          tone="info"
          href="/reports?status=in_progress"
        />
        <StatCard
          label="Resolved"
          value={data.resolved}
          icon={CheckCircle2}
          tone="success"
          href="/reports?status=resolved&status=closed"
        />
      </StatGrid>
      <IssueSection
        title="Recent reports"
        issues={data.recent}
        emptyText="You have not reported any issues yet"
        href="/reports"
        showReporter={false}
      />
    </div>
  );
}

export function ManagementDashboard() {
  const { data, error, isPending, refetch } =
    useDashboard<ManagementData>("management");
  if (isPending) return <Loading />;
  if (error) return <ErrorState error={error} onRetry={() => refetch()} />;
  return (
    <div className="space-y-8">
      <section aria-labelledby="management-pipeline">
        <GroupHeading id="management-pipeline">Workflow</GroupHeading>
        <WorkflowPipeline
          steps={[
            {
              label: "New",
              hint: "Waiting for review",
              value: data.new,
              href: "/issues?status=submitted",
            },
            {
              label: "Under review",
              hint: "Approve, reject or mark duplicate",
              value: data.under_review,
              href: "/issues?status=under_review",
            },
            {
              label: "Approved",
              hint: "Send to maintenance",
              value: data.approved,
              href: "/issues?status=approved",
            },
            {
              label: "With maintenance",
              hint: "Waiting for work to start",
              value: data.assigned,
              href: "/issues?status=assigned",
            },
            {
              label: "In progress",
              hint: "Being fixed",
              value: data.in_progress,
              href: "/issues?status=in_progress",
            },
          ]}
        />
      </section>
      <section aria-labelledby="management-attention">
        <GroupHeading id="management-attention">Needs attention</GroupHeading>
        <StatGrid columns={3}>
          <StatCard
            label="Critical and open"
            value={data.critical_open}
            icon={AlertTriangle}
            tone="danger"
            href="/issues?priority=critical"
          />
          <StatCard
            label="Delayed"
            hint="Open longer than expected"
            value={data.delayed}
            icon={Clock}
            tone="warning"
            href="/issues?delayed=true"
          />
          <StatCard
            label="All issues"
            value={data.total}
            icon={Layers}
            href="/issues"
          />
        </StatGrid>
      </section>
      <IssueSection
        title="Recent issues"
        issues={data.recent}
        emptyText="No issues reported yet"
        href="/issues"
      />
    </div>
  );
}

export function MaintenanceDashboard() {
  const { data, error, isPending, refetch } =
    useDashboard<MaintenanceData>("maintenance");
  if (isPending) return <Loading />;
  if (error) return <ErrorState error={error} onRetry={() => refetch()} />;
  return (
    <div className="space-y-6">
      <StatGrid>
        <StatCard
          label="New jobs"
          hint="Allocate workers to start"
          value={data.new}
          icon={Inbox}
          tone="warning"
          href="/issues?status=assigned"
        />
        <StatCard
          label="In progress"
          value={data.in_progress}
          icon={Wrench}
          tone="info"
          href="/issues?status=in_progress"
        />
        <StatCard
          label="Workers on the job"
          hint="Across all running jobs"
          value={data.workers}
          icon={HardHat}
        />
        <StatCard
          label="Delayed"
          hint="Open longer than expected"
          value={data.delayed}
          icon={Clock}
          tone="danger"
          href="/issues?delayed=true"
        />
      </StatGrid>
      <IssueSection
        title="Open jobs, oldest first"
        issues={data.jobs}
        emptyText="No open jobs"
        emptyIcon={CheckCircle2}
        href="/issues?sort=created_at"
      />
      {data.finished > 0 && (
        <p className="text-sm text-muted-foreground">
          {data.finished} finished job{data.finished === 1 ? "" : "s"}.{" "}
          <Link
            href="/issues?status=resolved&status=closed"
            className="font-medium text-primary underline-offset-4 hover:underline"
          >
            View
          </Link>
        </p>
      )}
    </div>
  );
}

export function ChairmanDashboard() {
  const { data, error, isPending, refetch } =
    useDashboard<ChairmanData>("chairman");
  if (isPending) return <Loading />;
  if (error) return <ErrorState error={error} onRetry={() => refetch()} />;
  const avg = data.average_resolution_days;
  return (
    <div className="space-y-6">
      <AskPanel />
      <StatGrid>
        <StatCard
          label="Total issues"
          value={data.total}
          icon={Layers}
          href="/issues"
        />
        <StatCard
          label="Open"
          value={data.open}
          icon={Hourglass}
          tone="warning"
          href="/issues?status=submitted&status=under_review&status=approved&status=in_progress"
        />
        <StatCard
          label="Resolved or closed"
          hint={
            avg === null
              ? "Avg. time to resolve: not enough data"
              : `Avg. time to resolve: ${avg} ${avg === 1 ? "day" : "days"}`
          }
          value={data.resolved}
          icon={CheckCircle2}
          tone="success"
          href="/issues?status=resolved&status=closed"
        />
        <StatCard
          label="Delayed"
          value={data.delayed_count}
          icon={Clock}
          tone="danger"
          href="/issues?delayed=true"
        />
      </StatGrid>
      <TrendChart data={data.trend} />
      <div className="grid gap-6 lg:grid-cols-2">
        <CountBarChart
          title="Issues by status"
          data={withLabels(data.by_status, STATUS_LABELS)}
        />
        <CountBarChart
          title="Issues by priority"
          data={withLabels(data.by_priority, PRIORITY_LABELS)}
        />
        <CountBarChart title="Issues by category" data={data.by_category} />
        <CountBarChart title="Most affected rooms" data={data.by_room} />
      </div>
      <IssueSection
        title="Critical and unresolved"
        issues={data.critical_unresolved}
        emptyText="No critical issues are open"
        emptyIcon={CheckCircle2}
        href="/issues?priority=critical"
      />
      <IssueSection
        title="Delayed issues"
        issues={data.delayed}
        emptyText="Nothing is delayed"
        emptyIcon={CheckCircle2}
        href="/issues?delayed=true"
      />
      <IssueSection
        title="Recent issues"
        issues={data.recent}
        emptyText="No issues reported yet"
        href="/issues"
      />
    </div>
  );
}

export function AdminDashboard() {
  const { data, error, isPending, refetch } = useDashboard<AdminData>("admin");
  if (isPending) return <Loading />;
  if (error) return <ErrorState error={error} onRetry={() => refetch()} />;
  return (
    <div className="space-y-8">
      <AskPanel />
      <section aria-labelledby="admin-accounts">
        <GroupHeading id="admin-accounts">Accounts and activity</GroupHeading>
        <StatGrid columns={3}>
          <StatCard
            label="Users"
            hint={`${data.active_users} active`}
            value={data.users}
            icon={Users}
            href="/admin/users"
          />
          <StatCard
            label="Issue categories"
            value={data.categories}
            icon={Tags}
            href="/admin/categories"
          />
          <StatCard
            label="Issues, all departments"
            value={data.issues}
            icon={ListChecks}
            href="/issues"
          />
        </StatGrid>
      </section>
      <section aria-labelledby="admin-structure">
        <GroupHeading id="admin-structure">Organization structure</GroupHeading>
        <StatGrid>
          <StatCard
            label="Departments"
            hint={
              data.departments_without_chairman > 0
                ? `${data.departments_without_chairman} without a chairman`
                : undefined
            }
            value={data.departments}
            icon={Building2}
            href="/admin/organization"
          />
          <StatCard
            label="Buildings"
            value={data.buildings}
            icon={Building2}
            href="/admin/organization"
          />
          <StatCard
            label="Floors"
            value={data.floors}
            icon={Layers}
            href="/admin/organization"
          />
          <StatCard
            label="Rooms"
            value={data.rooms}
            icon={DoorOpen}
            href="/admin/organization"
          />
        </StatGrid>
      </section>
    </div>
  );
}
