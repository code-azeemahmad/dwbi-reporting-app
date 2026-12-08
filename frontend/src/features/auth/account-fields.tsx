"use client";

import { ArrowBigUp, Eye, EyeOff, Loader2 } from "lucide-react";
import { useEffect, useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import type { CodeSent } from "@/types/api";

import {
  accountErrorMessage,
  cleanCode,
  retryAfterSeconds,
} from "./account-rules";

type InputProps = React.ComponentProps<"input"> & { id: string };

/** Password field with show/hide and a Caps Lock warning. Works with RHF `register`. */
export function PasswordInput({
  id,
  className,
  onBlur,
  onKeyDown,
  onKeyUp,
  "aria-describedby": describedBy,
  ...props
}: InputProps) {
  const [visible, setVisible] = useState(false);
  const [capsLock, setCapsLock] = useState(false);
  const capsId = `${id}-caps-lock`;
  const detect = (event: React.KeyboardEvent<HTMLInputElement>) =>
    setCapsLock(event.getModifierState("CapsLock"));

  return (
    <>
      <div className="relative">
        <Input
          {...props}
          id={id}
          type={visible ? "text" : "password"}
          className={cn("pr-12", className)}
          aria-describedby={
            [describedBy, capsLock && capsId].filter(Boolean).join(" ") ||
            undefined
          }
          onKeyDown={(event) => {
            detect(event);
            onKeyDown?.(event);
          }}
          onKeyUp={(event) => {
            detect(event);
            onKeyUp?.(event);
          }}
          onBlur={(event) => {
            setCapsLock(false);
            onBlur?.(event);
          }}
        />
        <Button
          type="button"
          variant="ghost"
          size="icon"
          className="absolute top-1/2 right-0.5 -translate-y-1/2 text-muted-foreground hover:text-foreground"
          aria-label={visible ? "Hide password" : "Show password"}
          aria-pressed={visible}
          aria-controls={id}
          onClick={() => setVisible((v) => !v)}
        >
          {visible ? <EyeOff aria-hidden /> : <Eye aria-hidden />}
        </Button>
      </div>
      {capsLock && (
        <p
          id={capsId}
          role="status"
          className="flex items-center gap-1.5 text-xs font-medium text-[var(--tone-warning-fg)]"
        >
          <ArrowBigUp aria-hidden className="size-4" /> Caps Lock is on
        </p>
      )}
    </>
  );
}

/** Six-digit code field: numeric keypad on phones, autofill from email, digits only. */
export function CodeInput({ onChange, className, ...props }: InputProps) {
  return (
    <Input
      {...props}
      type="text"
      inputMode="numeric"
      autoComplete="one-time-code"
      className={cn(
        "h-12 text-center font-mono text-2xl tracking-[0.5em] tabular-nums sm:h-12 sm:text-2xl",
        className,
      )}
      onChange={(event) => {
        event.target.value = cleanCode(event.target.value);
        onChange?.(event);
      }}
    />
  );
}

/** Whole seconds left until `seconds` from the last restart; ticks once a second. */
export function useCountdown(seconds: number) {
  const [deadline, setDeadline] = useState(() => Date.now() + seconds * 1000);
  const [now, setNow] = useState(() => Date.now());
  const done = now >= deadline;

  useEffect(() => {
    if (done) return;
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, [done]);

  return {
    remaining: Math.max(0, Math.ceil((deadline - now) / 1000)),
    restart: (next: number) => {
      const at = Date.now();
      setNow(at);
      setDeadline(at + next * 1000);
    },
  };
}

export function formatWait(seconds: number): string {
  const m = Math.floor(seconds / 60);
  const s = seconds % 60;
  return `${m}:${String(s).padStart(2, "0")}`;
}

/** "Resend code" that waits out the server's cooldown and shows how long is left. */
export function ResendCodeButton({
  initialWait,
  onResend,
}: {
  initialWait: number;
  onResend: () => Promise<CodeSent>;
}) {
  const { remaining, restart } = useCountdown(initialWait);
  const [pending, setPending] = useState(false);

  const resend = async () => {
    setPending(true);
    try {
      const sent = await onResend();
      restart(sent.resend_after_seconds);
      toast.success("A new code is on its way. Check your inbox.");
    } catch (error) {
      const wait = retryAfterSeconds(error);
      if (wait) restart(wait);
      toast.error(
        accountErrorMessage(error, "Could not send a new code. Try again."),
      );
    } finally {
      setPending(false);
    }
  };

  return (
    <Button
      type="button"
      variant="link"
      className="h-auto px-0"
      disabled={remaining > 0 || pending}
      onClick={resend}
    >
      {pending && <Loader2 className="animate-spin" aria-hidden />}
      {remaining > 0
        ? `Resend code in ${formatWait(remaining)}`
        : "Resend code"}
    </Button>
  );
}
