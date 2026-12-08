"use client";

import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { IDLE_TIMEOUT_MS } from "@/lib/config";

import {
  idleState,
  type IdleState,
  readLastActivity,
  recordActivity,
  sameIdleState,
} from "./idle";
import { signOut } from "./session";

const ACTIVITY_EVENTS = [
  "pointerdown",
  "keydown",
  "wheel",
  "touchstart",
  "scroll",
] as const;
const TICK_MS = 1_000;

/**
 * Signs the user out after IDLE_TIMEOUT_MS without activity in any tab, warning a minute
 * before. Mounted once inside the signed-in app shell.
 */
export function IdleSessionGuard() {
  const [state, setState] = useState<IdleState>({ phase: "active" });

  useEffect(() => {
    recordActivity(Date.now(), true);
    const onActivity = () => recordActivity();
    const tick = () => {
      const next = idleState(Date.now(), readLastActivity(), IDLE_TIMEOUT_MS);
      if (next.phase === "expired") void signOut({ reason: "idle" });
      setState((prev) => (sameIdleState(prev, next) ? prev : next));
    };
    const options = { capture: true, passive: true } as const;
    ACTIVITY_EVENTS.forEach((e) =>
      window.addEventListener(e, onActivity, options),
    );
    // Check straight away when the tab or the computer wakes up.
    document.addEventListener("visibilitychange", tick);
    const timer = window.setInterval(tick, TICK_MS);
    return () => {
      ACTIVITY_EVENTS.forEach((e) =>
        window.removeEventListener(e, onActivity, options),
      );
      document.removeEventListener("visibilitychange", tick);
      window.clearInterval(timer);
    };
  }, []);

  const staySignedIn = () => {
    recordActivity(Date.now(), true);
    setState({ phase: "active" });
  };

  return (
    <Dialog
      open={state.phase === "warning"}
      onOpenChange={(open) => !open && staySignedIn()}
    >
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Are you still there?</DialogTitle>
          <DialogDescription>
            For your security, you will be signed out in{" "}
            {state.phase === "warning" ? state.secondsLeft : 0} seconds because
            there has been no activity.
          </DialogDescription>
        </DialogHeader>
        <DialogFooter>
          <Button
            variant="outline"
            onClick={() => void signOut({ reason: "idle" })}
          >
            Sign out
          </Button>
          <Button autoFocus onClick={staySignedIn}>
            Stay signed in
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
