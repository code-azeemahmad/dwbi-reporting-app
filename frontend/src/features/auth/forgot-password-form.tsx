"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { CircleCheck, Loader2, MailCheck } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { CodeSent } from "@/types/api";

import { CodeInput, PasswordInput, ResendCodeButton } from "./account-fields";
import {
  accountErrorMessage,
  codeSchema,
  passwordPairSchema,
} from "./account-rules";
import { useForgotPassword, useResetPassword } from "./api";
import { useFieldIds, useResetOnHide } from "./form-hooks";

const emailSchema = z.object({
  email: z.email("Enter the email you sign in with"),
});

const resetSchema = z.object({ code: codeSchema }).and(passwordPairSchema);

function FieldError({ id, message }: { id: string; message?: string }) {
  if (!message) return null;
  return (
    <p id={id} className="text-sm text-destructive">
      {message}
    </p>
  );
}

function EmailStep({ onSent }: { onSent: (sent: CodeSent) => void }) {
  const forgot = useForgotPassword();
  const fieldId = useFieldIds();
  const form = useForm<z.infer<typeof emailSchema>>({
    resolver: zodResolver(emailSchema),
    defaultValues: { email: "" },
  });
  useResetOnHide(() => {
    form.reset();
    forgot.reset();
  });
  const error = form.formState.errors.email?.message;

  return (
    <form
      noValidate
      className="space-y-4"
      onSubmit={form.handleSubmit(({ email }) =>
        forgot.mutate(email, { onSuccess: onSent }),
      )}
    >
      {forgot.isError && (
        <Alert variant="destructive">
          <AlertDescription>
            {accountErrorMessage(
              forgot.error,
              "Could not send a code. Please try again.",
            )}
          </AlertDescription>
        </Alert>
      )}
      <div className="space-y-2">
        <Label htmlFor={fieldId("email")}>Email</Label>
        <Input
          id={fieldId("email")}
          type="email"
          autoComplete="username"
          aria-invalid={!!error}
          aria-describedby={error ? fieldId("email-error") : undefined}
          {...form.register("email")}
        />
        <FieldError id={fieldId("email-error")} message={error} />
      </div>
      <Button
        type="submit"
        size="lg"
        className="w-full"
        disabled={forgot.isPending}
      >
        {forgot.isPending && <Loader2 className="animate-spin" aria-hidden />}
        Email me a code
      </Button>
    </form>
  );
}

function ResetStep({ sent, onDone }: { sent: CodeSent; onDone: () => void }) {
  const reset = useResetPassword();
  const forgot = useForgotPassword();
  const fieldId = useFieldIds();
  const form = useForm<z.infer<typeof resetSchema>>({
    resolver: zodResolver(resetSchema),
    defaultValues: { code: "", password: "", confirm: "" },
  });
  const { errors } = form.formState;
  const minutes = Math.round(sent.expires_in_seconds / 60);

  return (
    <form
      noValidate
      className="space-y-4"
      onSubmit={form.handleSubmit(({ code, password }) =>
        reset.mutate(
          { email: sent.email, code, new_password: password },
          { onSuccess: onDone },
        ),
      )}
    >
      <Alert>
        <MailCheck aria-hidden />
        <AlertDescription>
          <span>
            If <strong className="break-all">{sent.email}</strong> has an
            account, we sent it a 6-digit code. It expires in {minutes} minutes.
          </span>
        </AlertDescription>
      </Alert>
      {reset.isError && (
        <Alert variant="destructive">
          <AlertDescription>
            {accountErrorMessage(
              reset.error,
              "Could not reset the password. Please try again.",
            )}
          </AlertDescription>
        </Alert>
      )}
      <div className="space-y-2">
        <Label htmlFor={fieldId("code")}>Code from the email</Label>
        <CodeInput
          id={fieldId("code")}
          autoFocus
          aria-invalid={!!errors.code}
          aria-describedby={errors.code ? fieldId("code-error") : undefined}
          {...form.register("code")}
        />
        <FieldError id={fieldId("code-error")} message={errors.code?.message} />
      </div>
      <div className="space-y-2">
        <Label htmlFor={fieldId("password")}>New password</Label>
        <PasswordInput
          id={fieldId("password")}
          autoComplete="new-password"
          aria-invalid={!!errors.password}
          aria-describedby={
            errors.password ? fieldId("password-error") : undefined
          }
          {...form.register("password")}
        />
        <FieldError
          id={fieldId("password-error")}
          message={errors.password?.message}
        />
      </div>
      <div className="space-y-2">
        <Label htmlFor={fieldId("confirm")}>Confirm new password</Label>
        <PasswordInput
          id={fieldId("confirm")}
          autoComplete="new-password"
          aria-invalid={!!errors.confirm}
          aria-describedby={
            errors.confirm ? fieldId("confirm-error") : undefined
          }
          {...form.register("confirm")}
        />
        <FieldError
          id={fieldId("confirm-error")}
          message={errors.confirm?.message}
        />
      </div>
      <Button
        type="submit"
        size="lg"
        className="w-full"
        disabled={reset.isPending}
      >
        {reset.isPending && <Loader2 className="animate-spin" aria-hidden />}
        Set new password
      </Button>
      <ResendCodeButton
        initialWait={sent.resend_after_seconds}
        onResend={() => forgot.mutateAsync(sent.email)}
      />
    </form>
  );
}

/** Forgot password: email a code, then set a new password with it (ADR-012). */
export function ForgotPasswordForm() {
  const [sent, setSent] = useState<CodeSent>();
  const [done, setDone] = useState(false);
  // Leaving the page abandons the reset; coming back starts again at the email step.
  useResetOnHide(() => {
    setSent(undefined);
    setDone(false);
  });

  if (done) {
    return (
      <div className="space-y-4">
        <Alert>
          <CircleCheck aria-hidden />
          <AlertDescription>
            Your password has been changed and every device was signed out. Sign
            in with your new password.
          </AlertDescription>
        </Alert>
        <Button asChild size="lg" className="w-full">
          <Link href="/login">Go to sign in</Link>
        </Button>
      </div>
    );
  }
  if (sent) return <ResetStep sent={sent} onDone={() => setDone(true)} />;
  return <EmailStep onSent={setSent} />;
}
