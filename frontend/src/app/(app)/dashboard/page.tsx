"use client";

import { FilePlus2 } from "lucide-react";
import Link from "next/link";

import { PageHeader } from "@/components/shared/page-header";
import { EmptyState } from "@/components/shared/states";
import { Button } from "@/components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useMe } from "@/features/auth/api";
import {
  AdminDashboard,
  ChairmanDashboard,
  MaintenanceDashboard,
  ManagementDashboard,
  TeacherDashboard,
} from "@/features/dashboard/dashboards";
import {
  dashboardsFor,
  hasRole,
  REPORTER_ROLES,
  type DashboardKind,
} from "@/lib/roles";
import { ROLE_LABELS } from "@/lib/labels";
import type { Me } from "@/types/api";

const TAB_LABELS: Record<DashboardKind, string> = {
  admin: "Administration",
  chairman: "Department analytics",
  management: "Issue management",
  maintenance: "Maintenance jobs",
  teacher: "My reports",
};

/** "Chairman · Computer Science": who you are acting as, and where. */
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
  const render = (kind: DashboardKind) => {
    switch (kind) {
      case "admin":
        return <AdminDashboard />;
      case "chairman":
        return <ChairmanDashboard />;
      case "management":
        return <ManagementDashboard />;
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
