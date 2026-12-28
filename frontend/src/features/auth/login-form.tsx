"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Loader2 } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiError } from "@/lib/api-client";

import { PasswordInput } from "./account-fields";
import { useLogin } from "./api";
import { useFieldIds, useResetOnHide } from "./form-hooks";
import { parseSignOutReason, SIGN_OUT_REASONS } from "./session";

export const loginSchema = z.object({
  email: z.email("Enter a valid email address"),
  password: z.string().min(1, "Enter your password"),
});

type LoginValues = z.infer<typeof loginSchema>;

/** Only allow same-app relative redirects (prevents open redirects via ?next=). */
const FALLBACK_PATH = "/dashboard";
const LOCAL_ORIGIN = "http://local.invalid";

/** Only same-origin, in-app paths are allowed as post-login redirects. */
export function safeNext(next: string | null): string {
  // Backslashes and control characters are normalized by URL parsers into "//host".
  if (!next || !next.startsWith("/") || /[\\\u0000-\u001f\u007f]/.test(next)) {
    return FALLBACK_PATH;
  }
  try {
    const url = new URL(next, LOCAL_ORIGIN);
    if (url.origin !== LOCAL_ORIGIN) return FALLBACK_PATH;
    return `${url.pathname}${url.search}${url.hash}`;
  } catch {
    return FALLBACK_PATH;
  }
}

function loginErrorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 429)
      return "Too many attempts. Please wait a few minutes and try again.";
    if (error.status === 401) return "Incorrect email or password.";
  }
  return "Sign-in failed. Please try again.";
}

export function LoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const login = useLogin();
  const form = useForm<LoginValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: "", password: "" },
  });
  const { errors } = form.formState;
  const fieldId = useFieldIds();
  const reason = parseSignOutReason(searchParams.get("reason"));

  // Nobody coming back to this page should find the last email, password or error.
  useResetOnHide(() => {
    form.reset();
    login.reset();
  });

  const onSubmit = form.handleSubmit((values) =>
    login.mutate(values, {
      onSuccess: () => {
        form.reset();
        router.replace(safeNext(searchParams.get("next")));
      },
    }),
  );

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-4">
      {reason && !login.isError && (
        <Alert role="status">
          <AlertDescription>{SIGN_OUT_REASONS[reason]}</AlertDescription>
        </Alert>
      )}
      {login.isError && (
        <Alert variant="destructive">
          <AlertDescription>{loginErrorMessage(login.error)}</AlertDescription>
        </Alert>
      )}
      <div className="space-y-2">
        <Label htmlFor={fieldId("email")}>Email</Label>
        <Input
          id={fieldId("email")}
          type="email"
          autoComplete="username"
          aria-invalid={!!errors.email}
          aria-describedby={errors.email ? fieldId("email-error") : undefined}
          {...form.register("email")}
        />
        {errors.email && (
          <p id={fieldId("email-error")} className="text-sm text-destructive">
            {errors.email.message}
          </p>
        )}
      </div>
      <div className="space-y-2">
        <div className="flex items-baseline justify-between gap-2">
          <Label htmlFor={fieldId("password")}>Password</Label>
          <Link
            href="/forgot-password"
            className="tap-area text-sm font-medium text-primary underline-offset-4 hover:underline"
          >
            Forgot password?
          </Link>
        </div>
        <PasswordInput
          id={fieldId("password")}
          autoComplete="current-password"
          aria-invalid={!!errors.password}
          aria-describedby={
            errors.password ? fieldId("password-error") : undefined
          }
          {...form.register("password")}
        />
        {errors.password && (
          <p
            id={fieldId("password-error")}
            className="text-sm text-destructive"
          >
            {errors.password.message}
          </p>
        )}
      </div>
      <Button
        type="submit"
        size="lg"
        className="w-full"
        disabled={login.isPending}
      >
        {login.isPending && <Loader2 className="animate-spin" aria-hidden />}
        Sign in
      </Button>
    </form>
  );
}
