import type { Me, RoleName } from "@/types/api";

export const MANAGEMENT_ROLES: RoleName[] = ["convenience_officer", "chairman"];
export const REPORTER_ROLES: RoleName[] = [
  "teacher",
  "convenience_officer",
  "chairman",
];

export function hasRole(me: Me | undefined, ...roles: RoleName[]): boolean {
  return !!me?.roles.some((g) => roles.includes(g.role));
}

/** Departments where the user holds any of the given roles (UI presentation only). */
export function departmentsWith(me: Me | undefined, ...roles: RoleName[]) {
  const seen = new Map<string, string>();
  for (const g of me?.roles ?? []) {
    if (roles.includes(g.role) && g.department_id) {
      seen.set(g.department_id, g.department_name ?? "Department");
    }
  }
  return [...seen].map(([id, name]) => ({ id, name }));
}

export type DashboardKind =
  "teacher" | "officer" | "chairman" | "maintenance" | "admin";

/** Dashboards available to a user, most senior first. */
export function dashboardsFor(me: Me | undefined): DashboardKind[] {
  const kinds: DashboardKind[] = [];
  if (hasRole(me, "system_admin")) kinds.push("admin");
  if (hasRole(me, "chairman")) kinds.push("chairman");
  if (hasRole(me, ...MANAGEMENT_ROLES)) kinds.push("officer");
  if (hasRole(me, "maintenance_staff")) kinds.push("maintenance");
  if (hasRole(me, ...REPORTER_ROLES)) kinds.push("teacher");
  return kinds;
}
