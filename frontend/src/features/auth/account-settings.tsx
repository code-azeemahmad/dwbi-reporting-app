"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Laptop, Loader2 } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { SectionCard } from "@/components/shared/section-card";
import { ErrorState, LoadingRows } from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { formatDateTime } from "@/lib/labels";
import type { SessionInfo } from "@/types/api";

import { PasswordInput } from "./account-fields";
import {
  accountErrorMessage,
  describeDevice,
  passwordPairSchema,
} from "./account-rules";
import {
  useChangePassword,
  useRevokeOtherSessions,
  useRevokeSession,
  useSessions,
} from "./api";
import { useResetOnHide } from "./form-hooks";
import { signOut } from "./session";

const changeSchema = z
  .object({ current: z.string().min(1, "Enter your current password") })
  .and(passwordPairSchema);

type ChangeValues = z.infer<typeof changeSchema>;

const EMPTY: ChangeValues = { current: "", password: "", confirm: "" };

const PASSWORD_FIELDS = [
  { name: "current", label: "Current password", auto: "current-password" },
  { name: "password", label: "New password", auto: "new-password" },
  { name: "confirm", label: "Confirm new password", auto: "new-password" },
] as const;

export function ChangePasswordCard() {
  const change = useChangePassword();
  const form = useForm<ChangeValues>({
    resolver: zodResolver(changeSchema),
    defaultValues: EMPTY,
  });
  const { errors } = form.formState;
  useResetOnHide(() => form.reset(EMPTY));

  const onSubmit = form.handleSubmit(({ current, password }) =>
    change.mutate(
      { current_password: current, new_password: password },
      {
        onSuccess: () => {
          form.reset(EMPTY);
          toast.success(
            "Password changed. Your other devices have been signed out.",
          );
        },
        onError: (error) =>
          toast.error(
            accountErrorMessage(error, "Could not change the password."),
          ),
      },
    ),
  );

  return (
    <SectionCard
      title="Password"
      description="Changing it signs out every other device. You will get an email confirming the change."
    >
      <form onSubmit={onSubmit} noValidate className="max-w-sm space-y-4">
        {PASSWORD_FIELDS.map((f) => {
          const message = errors[f.name]?.message;
          const errorId = `account-${f.name}-error`;
          return (
            <div key={f.name} className="space-y-2">
              <Label htmlFor={`account-${f.name}`}>{f.label}</Label>
              <PasswordInput
                id={`account-${f.name}`}
                autoComplete={f.auto}
                aria-invalid={!!message}
                aria-describedby={message ? errorId : undefined}
                {...form.register(f.name)}
              />
              {message && (
                <p id={errorId} className="text-sm text-destructive">
                  {message}
                </p>
              )}
            </div>
          );
        })}
        <Button type="submit" disabled={change.isPending}>
          {change.isPending && <Loader2 className="animate-spin" aria-hidden />}
          Change password
        </Button>
      </form>
    </SectionCard>
  );
}

function SessionRow({
  session,
  onSignOut,
}: {
  session: SessionInfo;
  onSignOut: (session: SessionInfo) => void;
}) {
  return (
    <li className="flex flex-wrap items-start justify-between gap-3 py-3">
      <div className="flex min-w-0 gap-3">
        <Laptop
          aria-hidden
          className="mt-0.5 size-5 shrink-0 text-muted-foreground"
        />
        <div className="min-w-0 text-sm">
          <p className="flex flex-wrap items-center gap-2 font-medium">
            {describeDevice(session.user_agent)}
            {session.current && <Badge variant="secondary">This device</Badge>}
          </p>
          <p className="text-muted-foreground">
            {session.ip_address ?? "Unknown network"} · last active{" "}
            {formatDateTime(session.last_used_at)}
          </p>
          <p className="text-xs text-muted-foreground">
            Signed in {formatDateTime(session.started_at)}
          </p>
        </div>
      </div>
      <Button variant="outline" size="sm" onClick={() => onSignOut(session)}>
        Sign out
      </Button>
    </li>
  );
}

export function SessionsCard() {
  const sessions = useSessions();
  const revoke = useRevokeSession();
  const revokeOthers = useRevokeOtherSessions();
  const [target, setTarget] = useState<SessionInfo>();
  const [confirmOthers, setConfirmOthers] = useState(false);
  const others = (sessions.data ?? []).filter((s) => !s.current).length;

  const signOutDevice = (session: SessionInfo) =>
    revoke.mutate(session.id, {
      onSuccess: () => {
        setTarget(undefined);
        // Load /login from scratch so nothing of this session stays in memory.
        if (session.current) void signOut();
        else toast.success("That device has been signed out.");
      },
      onError: (error) =>
        toast.error(accountErrorMessage(error, "Could not sign it out.")),
    });

  const signOutOthers = () =>
    revokeOthers.mutate(undefined, {
      onSuccess: () => {
        setConfirmOthers(false);
        toast.success("All other devices have been signed out.");
      },
      onError: (error) =>
        toast.error(accountErrorMessage(error, "Could not sign them out.")),
    });

  return (
    <SectionCard
      title="Where you are signed in"
      description="Sessions end after a few days without use. Sign out any device you do not recognise, then change your password."
      action={
        others > 0 ? (
          <Button
            variant="outline"
            size="sm"
            onClick={() => setConfirmOthers(true)}
          >
            Sign out all other devices
          </Button>
        ) : undefined
      }
    >
      {sessions.isPending ? (
        <LoadingRows rows={2} label="Loading sessions" />
      ) : sessions.isError ? (
        <ErrorState error={sessions.error} />
      ) : (
        <ul className="divide-y">
          {sessions.data.map((s) => (
            <SessionRow key={s.id} session={s} onSignOut={setTarget} />
          ))}
        </ul>
      )}
      <ConfirmDialog
        open={!!target}
        onOpenChange={(open) => !open && setTarget(undefined)}
        title={
          target?.current ? "Sign out of this device?" : "Sign out that device?"
        }
        description={
          target?.current
            ? "You will need to sign in again here."
            : `${describeDevice(target?.user_agent ?? null)} will be signed out straight away.`
        }
        confirmLabel="Sign out"
        destructive
        pending={revoke.isPending}
        onConfirm={() => target && signOutDevice(target)}
      />
      <ConfirmDialog
        open={confirmOthers}
        onOpenChange={setConfirmOthers}
        title="Sign out all other devices?"
        description={`${others} other ${others === 1 ? "device" : "devices"} will be signed out straight away. This device stays signed in.`}
        confirmLabel="Sign out others"
        destructive
        pending={revokeOthers.isPending}
        onConfirm={signOutOthers}
      />
    </SectionCard>
  );
}
