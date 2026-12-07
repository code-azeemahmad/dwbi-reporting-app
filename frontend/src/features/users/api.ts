"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api-client";
import type { Page, RoleName, UserRecord } from "@/types/api";

export interface RoleGrantInput {
  role: RoleName;
  department_id: string | null;
}

export interface UserInput {
  full_name: string;
  email: string;
  password?: string;
  roles: RoleGrantInput[];
}

export const userKeys = {
  all: ["users"] as const,
  list: (page: number, q: string) => ["users", "list", page, q] as const,
};

export function useUsers(page: number, q: string) {
  return useQuery({
    queryKey: userKeys.list(page, q),
    queryFn: () =>
      api.get<Page<UserRecord>>("/users", { page, page_size: 20, q }),
    placeholderData: (previous) => previous,
  });
}

export function useSaveUser() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }: { id?: string; body: UserInput }) =>
      id
        ? api.patch<UserRecord>(`/users/${id}`, body)
        : api.post<UserRecord>("/users", body),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: userKeys.all }),
  });
}

export function useSetUserStatus() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, is_active }: { id: string; is_active: boolean }) =>
      api.patch<UserRecord>(`/users/${id}/status`, { is_active }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: userKeys.all }),
  });
}
