"use client";

import { FilePlus2 } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { PageHeader } from "@/components/shared/page-header";
import { EmptyState } from "@/components/shared/states";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/native-select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useMe } from "@/features/auth/api";
import {
  AdminDashboard,
  ChairmanDashboard,
  MaintenanceDashboard,
  OfficerDashboard,
  TeacherDashboard,
} from "@/features/dashboard/dashboards";
import {
  dashboardsFor,
  departmentsWith,
  hasRole,
  MANAGEMENT_ROLES,
  REPORTER_ROLES,
  type DashboardKind,
} from "@/lib/roles";
import { ROLE_LABELS } from "@/lib/labels";
import type { Me } from "@/types/api";

const TAB_LABELS: Record<DashboardKind, string> = {
  admin: "Administration",
  chairman: "Department analytics",
  officer: "Issue management",
  maintenance: "My work",
  teacher: "My reports",
};

/** "Convenience officer · Computer Science": who you are acting as, and where. */
function contextLine(me: Me | undefined): string {
  if (!me) return "Your overview of facility issues.";
  const roles = [...new Set(me.roles.map((r) => ROLE_LABELS[r.role]))];
  const departments = [
    ...new Set(
      me.roles
        .map((r) => r.department_name)
        .filter((name): name is string => !!name),
    ),
  ];
  return [roles.join(", "), departments.join(", ")].filter(Boolean).join(" · ");
}

export default function DashboardPage() {
  const { data: me } = useMe();
  const kinds = dashboardsFor(me);
  const managed = departmentsWith(me, ...MANAGEMENT_ROLES);
  const [departmentId, setDepartmentId] = useState<string>("");

  const deptFilter =
    managed.length > 1 ? (
      <div className="flex w-full flex-col gap-1.5 sm:w-56">
        <Label htmlFor="dept-filter" className="text-xs text-muted-foreground">
          Department
        </Label>
        <NativeSelect
          id="dept-filter"
          value={departmentId}
          onChange={(e) => setDepartmentId(e.target.value)}
        >
          <option value="">All my departments</option>
          {managed.map((d) => (
            <option key={d.id} value={d.id}>
              {d.name}
            </option>
          ))}
        </NativeSelect>
      </div>
    ) : null;

  const render = (kind: DashboardKind) => {
    const dept = departmentId || undefined;
    switch (kind) {
      case "admin":
        return <AdminDashboard />;
      case "chairman":
        return <ChairmanDashboard departmentId={dept} />;
      case "officer":
        return <OfficerDashboard departmentId={dept} />;
      case "maintenance":
        return <MaintenanceDashboard />;
      case "teacher":
        return <TeacherDashboard />;
    }
  };

  return (
    <>
      <PageHeader
        title={`Welcome, ${me?.full_name ?? ""}`}
        description={contextLine(me)}
        actions={
          <>
            {deptFilter}
            {hasRole(me, ...REPORTER_ROLES) && (
              <Button asChild>
                <Link href="/issues/new">
                  <FilePlus2 aria-hidden /> Report an issue
                </Link>
              </Button>
            )}
          </>
        }
      />
      {kinds.length === 0 && (
        <EmptyState
          title="No role assigned"
          description="Ask a system administrator to assign you a role."
        />
      )}
      {kinds.length === 1 && render(kinds[0])}
      {kinds.length > 1 && (
        <Tabs defaultValue={kinds[0]}>
          <TabsList className="mb-4 w-full sm:w-fit">
            {kinds.map((k) => (
              <TabsTrigger key={k} value={k} className="flex-1 sm:flex-none">
                {TAB_LABELS[k]}
              </TabsTrigger>
            ))}
          </TabsList>
          {kinds.map((k) => (
            <TabsContent key={k} value={k}>
              {render(k)}
            </TabsContent>
          ))}
        </Tabs>
      )}
    </>
  );
}
