"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, type QueryValue } from "@/lib/api-client";
import type {
  Assignment,
  Comment,
  CommentVisibility,
  IssueDetail,
  IssueDocument,
  IssueImage,
  IssueListItem,
  IssuePriority,
  IssueStatus,
  Page,
  StatusHistoryEntry,
} from "@/types/api";

export interface IssueQuery {
  [key: string]: QueryValue | QueryValue[];
  page?: number;
  page_size?: number;
  status?: IssueStatus[];
  priority?: IssuePriority[];
  department_id?: string;
  category_id?: string;
  q?: string;
  reported_by_me?: boolean;
  assigned_to_me?: boolean;
  delayed?: boolean;
  sort?: string;
}

export const issueKeys = {
  all: ["issues"] as const,
  list: (query: IssueQuery) => ["issues", "list", query] as const,
  detail: (id: string) => ["issues", "detail", id] as const,
  part: (id: string, part: string) => ["issues", "detail", id, part] as const,
};

export function useIssues(query: IssueQuery) {
  return useQuery({
    queryKey: issueKeys.list(query),
    queryFn: ({ signal }) =>
      api.get<Page<IssueListItem>>("/issues", query, signal),
    placeholderData: (previous) => previous,
  });
}

export function useIssue(id: string) {
  return useQuery({
    queryKey: issueKeys.detail(id),
    queryFn: ({ signal }) =>
      api.get<IssueDetail>(`/issues/${id}`, undefined, signal),
  });
}

export function useIssueHistory(id: string) {
  return useQuery({
    queryKey: issueKeys.part(id, "history"),
    queryFn: () => api.get<StatusHistoryEntry[]>(`/issues/${id}/history`),
  });
}

export function useIssueImages(id: string) {
  return useQuery({
    queryKey: issueKeys.part(id, "images"),
    queryFn: () => api.get<IssueImage[]>(`/issues/${id}/images`),
    // Signed URLs are short-lived; refresh well before they expire.
    staleTime: 60_000,
    refetchInterval: 4 * 60_000,
  });
}

export function useIssueDocuments(id: string, enabled: boolean) {
  return useQuery({
    queryKey: issueKeys.part(id, "documents"),
    queryFn: () => api.get<IssueDocument[]>(`/issues/${id}/documents`),
    enabled,
    // Download links are short-lived; refresh well before they expire.
    staleTime: 60_000,
    refetchInterval: 4 * 60_000,
  });
}

export function useIssueComments(id: string) {
  return useQuery({
    queryKey: issueKeys.part(id, "comments"),
    queryFn: () => api.get<Comment[]>(`/issues/${id}/comments`),
  });
}

export function useIssueAssignments(id: string, enabled: boolean) {
  return useQuery({
    queryKey: issueKeys.part(id, "assignments"),
    queryFn: () => api.get<Assignment[]>(`/issues/${id}/assignments`),
    enabled,
  });
}

export interface NewIssue {
  department_id: string;
  building_id?: string | null;
  floor_id?: string | null;
  room_id?: string | null;
  category_id: string;
  title: string;
  description: string;
  priority: IssuePriority;
  estimated_cost?: string | null;
  requested_budget?: string | null;
  justification?: string | null;
  upload_ids: string[];
}

function useInvalidateIssue(id?: string) {
  const queryClient = useQueryClient();
  return () => {
    void queryClient.invalidateQueries({
      queryKey: id ? issueKeys.detail(id) : issueKeys.all,
    });
    void queryClient.invalidateQueries({ queryKey: ["issues", "list"] });
    void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    void queryClient.invalidateQueries({ queryKey: ["notifications"] });
  };
}

export function useCreateIssue() {
  const invalidate = useInvalidateIssue();
  return useMutation({
    mutationFn: (body: NewIssue) => api.post<IssueDetail>("/issues", body),
    onSuccess: invalidate,
  });
}

export function useUpdateIssue(id: string) {
  const invalidate = useInvalidateIssue(id);
  return useMutation({
    mutationFn: (body: Partial<NewIssue>) =>
      api.patch<IssueDetail>(`/issues/${id}`, body),
    onSuccess: invalidate,
  });
}

export function useChangeStatus(id: string) {
  const invalidate = useInvalidateIssue(id);
  return useMutation({
    mutationFn: (body: {
      status: IssueStatus;
      reason?: string;
      duplicate_of_id?: string;
    }) => api.patch<IssueDetail>(`/issues/${id}/status`, body),
    onSuccess: invalidate,
  });
}

export function useAssignIssue(id: string) {
  const invalidate = useInvalidateIssue(id);
  return useMutation({
    mutationFn: (body: { assigned_to: string; notes?: string }) =>
      api.post<IssueDetail>(`/issues/${id}/assignments`, body),
    onSuccess: invalidate,
  });
}

export function useAddComment(id: string) {
  const invalidate = useInvalidateIssue(id);
  return useMutation({
    mutationFn: (body: { content: string; visibility: CommentVisibility }) =>
      api.post<Comment>(`/issues/${id}/comments`, body),
    onSuccess: invalidate,
  });
}

export function useAttachImages(id: string) {
  const invalidate = useInvalidateIssue(id);
  return useMutation({
    mutationFn: (uploadIds: string[]) =>
      api.post<IssueImage[]>(`/issues/${id}/images`, { upload_ids: uploadIds }),
    onSuccess: invalidate,
  });
}

export function useDeleteImage(id: string) {
  const invalidate = useInvalidateIssue(id);
  return useMutation({
    mutationFn: (imageId: string) =>
      api.delete<void>(`/issues/${id}/images/${imageId}`),
    onSuccess: invalidate,
  });
}

export function useAddDocument(id: string) {
  const invalidate = useInvalidateIssue(id);
  return useMutation({
    mutationFn: (file: File) => {
      const form = new FormData();
      form.append("file", file);
      return api.post<IssueDocument>(`/issues/${id}/documents`, form);
    },
    onSuccess: invalidate,
  });
}

export function useDeleteDocument(id: string) {
  const invalidate = useInvalidateIssue(id);
  return useMutation({
    mutationFn: (documentId: string) =>
      api.delete<void>(`/issues/${id}/documents/${documentId}`),
    onSuccess: invalidate,
  });
}

export function useMaintenanceStaff(departmentId: string, enabled: boolean) {
  return useQuery({
    queryKey: ["users", "maintenance-staff", departmentId],
    queryFn: () =>
      api.get<{ id: string; full_name: string; email: string }[]>(
        "/users/maintenance-staff",
        {
          department_id: departmentId,
        },
      ),
    enabled,
  });
}
