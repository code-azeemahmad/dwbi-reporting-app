"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Loader2, MailCheck } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Controller, useForm, useWatch } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Combobox } from "@/components/ui/combobox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { CodeSent, SignupDepartment } from "@/types/api";

import { CodeInput, PasswordInput, ResendCodeButton } from "./account-fields";
import {
  accountErrorMessage,
  codeSchema,
  newPasswordSchema,
} from "./account-rules";
import {
  useResendSignupCode,
  useSignup,
  useSignupDepartments,
  useVerifySignup,
} from "./api";
import { useFieldIds, useResetOnHide } from "./form-hooks";

const LOOKUP_DELAY_MS = 500;

export const signupSchema = z
  .object({
    full_name: z.string().trim().min(1, "Enter your full name").max(200),
    email: z.email("Enter your university email address"),
    department_id: z.string().min(1, "Choose your department"),
    password: newPasswordSchema,
    confirm: z.string(),
  })
  .refine((v) => v.password.trim() === v.confirm.trim(), {
    message: "The passwords do not match",
    path: ["confirm"],
  });

type SignupValues = z.infer<typeof signupSchema>;

const EMPTY: SignupValues = {
  full_name: "",
  email: "",
  department_id: "",
  password: "",
  confirm: "",
};

function useDebounced<T>(value: T, delayMs: number): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), delayMs);
    return () => clearTimeout(timer);
  }, [value, delayMs]);
  return debounced;
}

function FieldError({ id, message }: { id: string; message?: string }) {
  if (!message) return null;
  return (
    <p id={id} className="text-sm text-destructive">
      {message}
    </p>
  );
}

/** Help text under the department field, by lookup state. */
export function departmentHint(
  email: string,
  state: { fetching: boolean; failed: boolean; options?: SignupDepartment[] },
): string {
  const domain = email.includes("@") ? email.split("@").pop() : "";
  if (state.fetching) return "Finding departments for your email…";
  if (state.failed) return "Could not load departments. Try again.";
  if (!state.options)
    return "Enter your university email to see your department.";
  if (state.options.length === 0)
    return `No department accepts sign-ups from @${domain}. Use your university email, or ask your administrator for an account.`;
  return "";
}

function DetailsStep({
  initial,
  onCodeSent,
}: {
  initial: SignupValues;
  onCodeSent: (values: SignupValues, sent: CodeSent) => void;
}) {
  const signup = useSignup();
  const fieldId = useFieldIds();
  const form = useForm<SignupValues>({
    resolver: zodResolver(signupSchema),
    defaultValues: initial,
  });
  useResetOnHide(() => {
    form.reset(EMPTY);
    signup.reset();
  });
  const { errors } = form.formState;
  const email = useWatch({ control: form.control, name: "email" });
  const lookup = useSignupDepartments(
    useDebounced(email.trim(), LOOKUP_DELAY_MS),
  );
  const options = lookup.data ?? [];
  const onlyOption = options.length === 1 ? options[0]?.id : undefined;
  const hint = departmentHint(email, {
    fetching: lookup.isFetching,
    failed: lookup.isError,
    options: lookup.data,
  });

  // One matching department: choose it, so the teacher has nothing to pick. Drop a choice
  // that a changed email no longer allows, or it would be submitted unseen.
  const { getValues, setValue } = form;
  const accepted = lookup.data;
  useEffect(() => {
    if (!accepted) return;
    if (onlyOption) setValue("department_id", onlyOption);
    else if (!accepted.some((d) => d.id === getValues("department_id")))
      setValue("department_id", "");
  }, [accepted, onlyOption, getValues, setValue]);

  const onSubmit = form.handleSubmit((values) =>
    signup.mutate(
      {
        full_name: values.full_name,
        email: values.email,
        password: values.password,
        department_id: values.department_id,
      },
      { onSuccess: (sent) => onCodeSent(values, sent) },
    ),
  );

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-4">
      {signup.isError && (
        <Alert variant="destructive">
          <AlertDescription>
            {accountErrorMessage(
              signup.error,
              "Sign-up failed. Please try again.",
            )}
          </AlertDescription>
        </Alert>
      )}
      <div className="space-y-2">
        <Label htmlFor={fieldId("full_name")}>Full name</Label>
        <Input
          id={fieldId("full_name")}
          autoComplete="name"
          aria-invalid={!!errors.full_name}
          aria-describedby={
            errors.full_name ? fieldId("full_name-error") : undefined
          }
          {...form.register("full_name")}
        />
        <FieldError
          id={fieldId("full_name-error")}
          message={errors.full_name?.message}
        />
      </div>
      <div className="space-y-2">
        <Label htmlFor={fieldId("email")}>University email</Label>
        <Input
          id={fieldId("email")}
          type="email"
          autoComplete="email"
          aria-invalid={!!errors.email}
          aria-describedby={errors.email ? fieldId("email-error") : undefined}
          {...form.register("email")}
        />
        <FieldError
          id={fieldId("email-error")}
          message={errors.email?.message}
        />
      </div>
      <div className="space-y-2">
        <Label htmlFor={fieldId("department_id")}>Department</Label>
        <Controller
          control={form.control}
          name="department_id"
          render={({ field }) => (
            <Combobox
              {...field}
              id={fieldId("department_id")}
              options={options.map((d) => ({ value: d.id, label: d.name }))}
              placeholder="Choose your department"
              searchPlaceholder="Search departments"
              emptyText="No department found"
              disabled={options.length === 0}
              aria-invalid={!!errors.department_id}
              aria-describedby={
                [
                  hint && fieldId("department-hint"),
                  errors.department_id && fieldId("department-error"),
                ]
                  .filter(Boolean)
                  .join(" ") || undefined
              }
            />
          )}
        />
        {hint && (
          <p
            id={fieldId("department-hint")}
            className="text-xs text-muted-foreground"
          >
            {hint}
          </p>
        )}
        <FieldError
          id={fieldId("department-error")}
          message={errors.department_id?.message}
        />
      </div>
      <div className="space-y-2">
        <Label htmlFor={fieldId("password")}>Password</Label>
        <PasswordInput
          id={fieldId("password")}
          autoComplete="new-password"
          aria-invalid={!!errors.password}
          aria-describedby={
            errors.password
              ? fieldId("password-error")
              : fieldId("password-hint")
          }
          {...form.register("password")}
        />
        {errors.password ? (
          <FieldError
            id={fieldId("password-error")}
            message={errors.password.message}
          />
        ) : (
          <p
            id={fieldId("password-hint")}
            className="text-xs text-muted-foreground"
          >
            At least 10 characters. A few unrelated words work well.
          </p>
        )}
      </div>
      <div className="space-y-2">
        <Label htmlFor={fieldId("confirm")}>Confirm password</Label>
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
        disabled={signup.isPending}
      >
        {signup.isPending && <Loader2 className="animate-spin" aria-hidden />}
        Send verification code
      </Button>
    </form>
  );
}

const verifySchema = z.object({ code: codeSchema });

function VerifyStep({ sent, onBack }: { sent: CodeSent; onBack: () => void }) {
  const router = useRouter();
  const verify = useVerifySignup();
  const resend = useResendSignupCode();
  const fieldId = useFieldIds();
  const form = useForm<z.infer<typeof verifySchema>>({
    resolver: zodResolver(verifySchema),
    defaultValues: { code: "" },
  });
  const error = form.formState.errors.code?.message;
  const minutes = Math.round(sent.expires_in_seconds / 60);

  const onSubmit = form.handleSubmit(({ code }) =>
    verify.mutate(
      { email: sent.email, code },
      {
        onSuccess: (me) => {
          toast.success(`Welcome, ${me.full_name}. Your account is ready.`);
          router.replace("/dashboard");
        },
      },
    ),
  );

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-4">
      <Alert>
        <MailCheck aria-hidden />
        <AlertDescription>
          <span>
            We sent a 6-digit code to{" "}
            <strong className="break-all">{sent.email}</strong>. It expires in{" "}
            {minutes} minutes. Check your spam folder if it does not arrive.
          </span>
        </AlertDescription>
      </Alert>
      {verify.isError && (
        <Alert variant="destructive">
          <AlertDescription>
            {accountErrorMessage(
              verify.error,
              "Verification failed. Please try again.",
            )}
          </AlertDescription>
        </Alert>
      )}
      <div className="space-y-2">
        <Label htmlFor={fieldId("code")}>Verification code</Label>
        <CodeInput
          id={fieldId("code")}
          autoFocus
          aria-invalid={!!error}
          aria-describedby={error ? fieldId("code-error") : undefined}
          {...form.register("code")}
        />
        <FieldError id={fieldId("code-error")} message={error} />
      </div>
      <Button
        type="submit"
        size="lg"
        className="w-full"
        disabled={verify.isPending}
      >
        {verify.isPending && <Loader2 className="animate-spin" aria-hidden />}
        Verify and create account
      </Button>
      <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
        <ResendCodeButton
          initialWait={sent.resend_after_seconds}
          onResend={() => resend.mutateAsync(sent.email)}
        />
        <Button
          type="button"
          variant="link"
          className="h-auto px-0"
          onClick={onBack}
        >
          Change details
        </Button>
      </div>
    </form>
  );
}

/** Teacher self sign-up: details, then the emailed code (ADR-012). */
export function SignupForm() {
  const [details, setDetails] = useState<SignupValues>(EMPTY);
  const [sent, setSent] = useState<CodeSent>();
  // Leaving the page abandons the sign-up; coming back starts again, empty.
  useResetOnHide(() => {
    setDetails(EMPTY);
    setSent(undefined);
  });

  if (sent) {
    return <VerifyStep sent={sent} onBack={() => setSent(undefined)} />;
  }
  return (
    <DetailsStep
      initial={details}
      onCodeSent={(values, codeSent) => {
        // Passwords are not kept for "Change details"; the teacher retypes them.
        setDetails({ ...values, password: "", confirm: "" });
        setSent(codeSent);
      }}
    />
  );
}
