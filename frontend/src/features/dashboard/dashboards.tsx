"use client";

import {
  AlertTriangle,
  Building2,
  CheckCircle2,
  ClipboardList,
  Clock,
  FilePlus2,
  Hourglass,
  Inbox,
  Layers,
  Search,
  Tags,
  UserCheck,
  Users,
  Wrench,
  XCircle,
} from "lucide-react";
import Link from "next/link";

import { IssueTable } from "@/components/issues/issue-table";
import {
  EmptyState,
  ErrorState,
  LoadingRows,
} from "@/components/shared/states";
import { StatCard } from "@/components/shared/stat-card";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type {
  AdminDashboard as AdminData,
  ChairmanDashboard as ChairmanData,
  IssueListItem,
  MaintenanceDashboard as MaintenanceData,
  OfficerDashboard as OfficerData,
  TeacherDashboard as TeacherData,
} from "@/types/api";

import { useDashboard } from "./api";
import { CountBarChart, TrendChart } from "./charts";

function Loading() {
  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {Array.from({ length: 4 }, (_, i) => (
          <LoadingRows key={i} rows={1} />
        ))}
      </div>
      <LoadingRows rows={5} />
    </div>
  );
}

function StatGrid({ children }: { children: React.ReactNode }) {
  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">{children}</div>
  );
}

function IssueSection({
  title,
  issues,
  emptyText,
  href,
  showReporter = true,
}: {
  title: string;
  issues: IssueListItem[];
  emptyText: string;
  href?: string;
  showReporter?: boolean;
}) {
  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between">
        <CardTitle className="text-base">{title}</CardTitle>
        {href && (
          <Button variant="link" size="sm" asChild>
            <Link href={href}>View all</Link>
          </Button>
        )}
      </CardHeader>
      <CardContent>
        {issues.length === 0 ? (
          <EmptyState title={emptyText} />
        ) : (
          <IssueTable issues={issues} showReporter={showReporter} />
        )}
      </CardContent>
    </Card>
  );
}

export function TeacherDashboard() {
  const { data, error, isPending, refetch } =
    useDashboard<TeacherData>("teacher");
  if (isPending) return <Loading />;
  if (error) return <ErrorState error={error} onRetry={() => refetch()} />;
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
          label="Pending"
          value={data.pending}
          icon={Hourglass}
          tone="warning"
          href="/reports?status=submitted&status=under_review&status=approved&status=assigned"
        />
        <StatCard
          label="In progress"
          value={data.in_progress}
          icon={Wrench}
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

export function OfficerDashboard({ departmentId }: { departmentId?: string }) {
  const { data, error, isPending, refetch } = useDashboard<OfficerData>(
    "officer",
    departmentId,
  );
  if (isPending) return <Loading />;
  if (error) return <ErrorState error={error} onRetry={() => refetch()} />;
  return (
    <div className="space-y-6">
      <StatGrid>
        <StatCard
          label="New (submitted)"
          value={data.new}
          icon={Inbox}
          href="/issues?status=submitted"
        />
        <StatCard
          label="Under review"
          value={data.under_review}
          icon={Search}
          tone="warning"
          href="/issues?status=under_review"
        />
        <StatCard
          label="Approved, unassigned"
          value={data.unassigned}
          icon={UserCheck}
          href="/issues?status=approved"
        />
        <StatCard
          label="Assigned / in progress"
          value={data.in_progress}
          icon={Wrench}
          href="/issues?status=assigned&status=in_progress"
        />
        <StatCard
          label="Critical open"
          value={data.critical_open}
          icon={AlertTriangle}
          tone="danger"
          href="/issues?priority=critical"
        />
        <StatCard
          label="Delayed"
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
      <IssueSection
        title="Recent issues"
        issues={data.recent}
        emptyText="No issues reported yet"
        href="/issues"
      />
    </div>
  );
}

export function ChairmanDashboard({ departmentId }: { departmentId?: string }) {
  const { data, error, isPending, refetch } = useDashboard<ChairmanData>(
    "chairman",
    departmentId,
  );
  if (isPending) return <Loading />;
  if (error) return <ErrorState error={error} onRetry={() => refetch()} />;
  return (
    <div className="space-y-6">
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
        />
        <StatCard
          label="Resolved / closed"
          value={data.resolved}
          icon={CheckCircle2}
          tone="success"
        />
        <StatCard
          label="Delayed"
          value={data.delayed_count}
          icon={Clock}
          tone="danger"
          href="/issues?delayed=true"
        />
      </StatGrid>
      <p className="text-sm text-muted-foreground">
        Average resolution time:{" "}
        <span className="font-medium text-foreground">
          {data.average_resolution_days === null
            ? "not enough data"
            : `${data.average_resolution_days} days`}
        </span>
      </p>
      <TrendChart data={data.trend} />
      <div className="grid gap-6 lg:grid-cols-2">
        <CountBarChart title="Issues by status" data={data.by_status} />
        <CountBarChart title="Issues by priority" data={data.by_priority} />
        <CountBarChart title="Issues by category" data={data.by_category} />
        <CountBarChart title="Most affected rooms" data={data.by_room} />
      </div>
      <IssueSection
        title="Critical unresolved"
        issues={data.critical_unresolved}
        emptyText="No critical issues open"
        href="/issues?priority=critical"
      />
      <IssueSection
        title="Delayed issues"
        issues={data.delayed}
        emptyText="Nothing is delayed"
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

export function MaintenanceDashboard() {
  const { data, error, isPending, refetch } =
    useDashboard<MaintenanceData>("maintenance");
  if (isPending) return <Loading />;
  if (error) return <ErrorState error={error} onRetry={() => refetch()} />;
  return (
    <div className="space-y-6">
      <StatGrid>
        <StatCard
          label="Assigned, not started"
          value={data.assigned}
          icon={Inbox}
          href="/assigned?status=assigned"
        />
        <StatCard
          label="In progress"
          value={data.in_progress}
          icon={Wrench}
          tone="warning"
          href="/assigned?status=in_progress"
        />
        <StatCard
          label="Resolved"
          value={data.resolved}
          icon={CheckCircle2}
          tone="success"
        />
      </StatGrid>
      <IssueSection
        title="My assignments"
        issues={data.recent}
        emptyText="Nothing is assigned to you"
        href="/assigned"
      />
    </div>
  );
}

export function AdminDashboard() {
  const { data, error, isPending, refetch } = useDashboard<AdminData>("admin");
  if (isPending) return <Loading />;
  if (error) return <ErrorState error={error} onRetry={() => refetch()} />;
  return (
    <StatGrid>
      <StatCard
        label={`Users (${data.active_users} active)`}
        value={data.users}
        icon={Users}
        href="/admin/users"
      />
      <StatCard
        label="Departments"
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
        icon={FilePlus2}
        href="/admin/organization"
      />
      <StatCard
        label="Categories"
        value={data.categories}
        icon={Tags}
        href="/admin/categories"
      />
      <StatCard
        label="Issues (all departments)"
        value={data.issues}
        icon={XCircle}
        href="/issues"
      />
    </StatGrid>
  );
}
