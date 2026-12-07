import {
  Bell,
  Building2,
  ClipboardList,
  FilePlus2,
  FolderKanban,
  LayoutDashboard,
  ListChecks,
  Tags,
  Users,
  Wrench,
  type LucideIcon,
} from "lucide-react";

import { hasRole, MANAGEMENT_ROLES, REPORTER_ROLES } from "@/lib/roles";
import type { Me } from "@/types/api";

export interface NavItem {
  href: string;
  label: string;
  icon: LucideIcon;
}

export interface NavGroup {
  label: string;
  items: NavItem[];
}

const ADMIN_HREFS = new Set([
  "/admin/users",
  "/admin/organization",
  "/admin/categories",
]);

/** Daily work first, configuration apart, so each group stays short and scannable. */
export function navGroupsFor(me: Me | undefined): NavGroup[] {
  const items = navItemsFor(me);
  const work = items.filter((i) => !ADMIN_HREFS.has(i.href));
  const admin = items.filter((i) => ADMIN_HREFS.has(i.href));
  return [
    { label: "Work", items: work },
    ...(admin.length > 0 ? [{ label: "Administration", items: admin }] : []),
  ];
}

/** The nav label of the page at `pathname`, for the compact mobile header. */
export function pageLabelFor(
  me: Me | undefined,
  pathname: string,
): string | undefined {
  const match = navItemsFor(me)
    .filter((i) => pathname === i.href || pathname.startsWith(`${i.href}/`))
    .sort((a, b) => b.href.length - a.href.length)[0];
  if (!match) return undefined;
  if (match.href === "/issues" && pathname !== "/issues") return "Issue";
  return match.label;
}

/** Navigation is presentation only; the API enforces every permission. */
export function navItemsFor(me: Me | undefined): NavItem[] {
  const items: NavItem[] = [
    { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  ];
  if (hasRole(me, ...REPORTER_ROLES)) {
    items.push({
      href: "/issues/new",
      label: "Report an issue",
      icon: FilePlus2,
    });
    items.push({ href: "/reports", label: "My reports", icon: ClipboardList });
  }
  if (hasRole(me, ...MANAGEMENT_ROLES) || hasRole(me, "system_admin")) {
    items.push({ href: "/issues", label: "All issues", icon: FolderKanban });
  }
  if (hasRole(me, "maintenance_staff")) {
    items.push({ href: "/assigned", label: "My assignments", icon: Wrench });
  }
  items.push({ href: "/notifications", label: "Notifications", icon: Bell });
  if (hasRole(me, "system_admin")) {
    items.push({ href: "/admin/users", label: "Users", icon: Users });
    items.push({
      href: "/admin/organization",
      label: "Organization",
      icon: Building2,
    });
    items.push({ href: "/admin/categories", label: "Categories", icon: Tags });
  }
  return items;
}

export const APP_NAME = "Facility Issues";
export const APP_ICON = ListChecks;
