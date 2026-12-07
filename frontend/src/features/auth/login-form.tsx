"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { ArrowBigUp, Eye, EyeOff, Loader2 } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiError } from "@/lib/api-client";

import { useLogin } from "./api";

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
  const [showPassword, setShowPassword] = useState(false);
  const [capsLock, setCapsLock] = useState(false);
  const detectCapsLock = (event: React.KeyboardEvent<HTMLInputElement>) =>
    setCapsLock(event.getModifierState("CapsLock"));

  const onSubmit = form.handleSubmit((values) =>
    login.mutate(values, {
      onSuccess: () => router.replace(safeNext(searchParams.get("next"))),
    }),
  );

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-4">
      {login.isError && (
        <Alert variant="destructive">
          <AlertDescription>{loginErrorMessage(login.error)}</AlertDescription>
        </Alert>
      )}
      <div className="space-y-2">
        <Label htmlFor="email">Email</Label>
        <Input
          id="email"
          type="email"
          autoComplete="username"
          aria-invalid={!!errors.email}
          aria-describedby={errors.email ? "email-error" : undefined}
          {...form.register("email")}
        />
        {errors.email && (
          <p id="email-error" className="text-sm text-destructive">
            {errors.email.message}
          </p>
        )}
      </div>
      <div className="space-y-2">
        <Label htmlFor="password">Password</Label>
        <div className="relative">
          <Input
            id="password"
            type={showPassword ? "text" : "password"}
            autoComplete="current-password"
            className="pr-12"
            aria-invalid={!!errors.password}
            aria-describedby={
              [errors.password && "password-error", capsLock && "caps-lock"]
                .filter(Boolean)
                .join(" ") || undefined
            }
            onKeyUp={detectCapsLock}
            onKeyDown={detectCapsLock}
            {...form.register("password", {
              onBlur: () => setCapsLock(false),
            })}
          />
          <Button
            type="button"
            variant="ghost"
            size="icon"
            className="absolute top-1/2 right-0.5 -translate-y-1/2 text-muted-foreground hover:text-foreground"
            aria-label={showPassword ? "Hide password" : "Show password"}
            aria-pressed={showPassword}
            aria-controls="password"
            onClick={() => setShowPassword((v) => !v)}
          >
            {showPassword ? <EyeOff aria-hidden /> : <Eye aria-hidden />}
          </Button>
        </div>
        {capsLock && (
          <p
            id="caps-lock"
            role="status"
            className="flex items-center gap-1.5 text-xs font-medium text-[var(--tone-warning-fg)]"
          >
            <ArrowBigUp aria-hidden className="size-4" /> Caps Lock is on
          </p>
        )}
        {errors.password && (
          <p id="password-error" className="text-sm text-destructive">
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
