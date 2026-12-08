"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, ApiError } from "@/lib/api-client";
import { broadcastAuthEvent, signOut } from "./session";
import type { CodeSent, Me, SessionInfo, SignupDepartment } from "@/types/api";

export const authKeys = { me: ["auth", "me"] as const };

export function useMe() {
  return useQuery({
    queryKey: authKeys.me,
    queryFn: ({ signal }) => api.get<Me>("/auth/me", undefined, signal),
    retry: (count, error) =>
      !(error instanceof ApiError && error.status === 401) && count < 2,
    staleTime: 5 * 60_000,
    // Coming back to the tab re-checks the session, so one revoked elsewhere ends here too.
    refetchOnWindowFocus: true,
  });
}

export function useLogin() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: { email: string; password: string }) =>
      api.post<Me>("/auth/login", body),
    onSuccess: (me) => {
      queryClient.clear();
      queryClient.setQueryData(authKeys.me, me);
      broadcastAuthEvent("login");
    },
  });
}

/** Sign out: ends the session, signs out the other tabs and reloads /login (see session.ts). */
export function useLogout() {
  return useMutation({ mutationFn: () => signOut() });
}

// --- Self sign-up (teachers) ------------------------------------------------------------

export interface SignupInput {
  full_name: string;
  email: string;
  password: string;
  department_id: string;
}

/** Departments accepting sign-ups from the email's domain (only once it looks complete). */
export function useSignupDepartments(email: string) {
  const domain = email.includes("@") ? email.split("@").pop() : "";
  const enabled = !!domain && domain.includes(".");
  return useQuery({
    queryKey: ["auth", "signup-departments", domain?.toLowerCase()],
    queryFn: ({ signal }) =>
      api.get<SignupDepartment[]>(
        "/auth/signup/departments",
        { email },
        signal,
      ),
    enabled,
    staleTime: 5 * 60_000,
    retry: false,
  });
}

export function useSignup() {
  return useMutation({
    mutationFn: (body: SignupInput) => api.post<CodeSent>("/auth/signup", body),
  });
}

export function useResendSignupCode() {
  return useMutation({
    mutationFn: (email: string) =>
      api.post<CodeSent>("/auth/signup/resend", { email }),
  });
}

export function useVerifySignup() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: { email: string; code: string }) =>
      api.post<Me>("/auth/signup/verify", body),
    onSuccess: (me) => {
      queryClient.clear();
      queryClient.setQueryData(authKeys.me, me);
      broadcastAuthEvent("login");
    },
  });
}

// --- Passwords --------------------------------------------------------------------------

export function useForgotPassword() {
  return useMutation({
    mutationFn: (email: string) =>
      api.post<CodeSent>("/auth/password/forgot", { email }),
  });
}

export function useResetPassword() {
  return useMutation({
    mutationFn: (body: { email: string; code: string; new_password: string }) =>
      api.post<void>("/auth/password/reset", body),
  });
}

export function useChangePassword() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: { current_password: string; new_password: string }) =>
      api.post<void>("/auth/password/change", body),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: sessionKeys.all }),
  });
}

// --- Sessions ---------------------------------------------------------------------------

export const sessionKeys = { all: ["auth", "sessions"] as const };

export function useSessions() {
  return useQuery({
    queryKey: sessionKeys.all,
    queryFn: ({ signal }) =>
      api.get<SessionInfo[]>("/auth/sessions", undefined, signal),
  });
}

export function useRevokeSession() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.delete<void>(`/auth/sessions/${id}`),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: sessionKeys.all }),
  });
}

export function useRevokeOtherSessions() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => api.post<void>("/auth/sessions/revoke-others"),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: sessionKeys.all }),
  });
}
