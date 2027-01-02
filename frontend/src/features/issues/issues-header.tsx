"use client";

import { PageHeader } from "@/components/shared/page-header";
import { useMe } from "@/features/auth/api";
import { hasRole } from "@/lib/roles";

/** The list is the same page for everyone; what it holds depends on the role. */
export function IssuesHeader() {
  const { data: me } = useMe();
  const jobsOnly =
    hasRole(me, "maintenance_officer") &&
    !hasRole(me, "chairman", "system_admin");
  const title = jobsOnly ? "My jobs" : "All issues";
  return (
    <PageHeader
      title={title}
      description={
        jobsOnly
          ? "Issues that chairmen have sent to you."
          : "Every issue you are authorised to see."
      }
      breadcrumbs={[
        { label: "Dashboard", href: "/dashboard" },
        { label: title },
      ]}
    />
  );
}
