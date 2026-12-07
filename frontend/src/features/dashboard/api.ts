"use client";

import { useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api-client";
import type { DashboardKind } from "@/lib/roles";

export function useDashboard<T>(kind: DashboardKind, departmentId?: string) {
  return useQuery({
    queryKey: ["dashboard", kind, departmentId ?? "all"],
    queryFn: () =>
      api.get<T>(`/dashboard/${kind}`, { department_id: departmentId }),
  });
}
