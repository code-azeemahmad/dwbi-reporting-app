import type { Me, RoleName } from "@/types/api";

export const REPORTER_ROLES: RoleName[] = ["teacher", "chairman"];
/** Roles that belong to no department. */
export const SYSTEM_WIDE_ROLES: RoleName[] = [
  "system_admin",
  "maintenance_officer",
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
  "teacher" | "management" | "chairman" | "maintenance" | "admin";

/** Dashboards available to a user, most senior first. */
export function dashboardsFor(me: Me | undefined): DashboardKind[] {
  const kinds: DashboardKind[] = [];
  if (hasRole(me, "system_admin")) kinds.push("admin");
  if (hasRole(me, "chairman")) kinds.push("chairman", "management");
  if (hasRole(me, "maintenance_officer")) kinds.push("maintenance");
  if (hasRole(me, ...REPORTER_ROLES)) kinds.push("teacher");
  return kinds;
}
