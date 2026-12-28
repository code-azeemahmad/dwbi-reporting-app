"use client";

import { CameraOff, MicOff, SwitchCamera, X } from "lucide-react";
import { Dialog } from "radix-ui";
import { useEffect, useEffectEvent, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

import { CAMERA_PROBLEMS, MAX_VIDEO_MS, recordingType } from "./camera-capture";
import { ShutterButton, type CaptureMode } from "./shutter-button";
import { useCamera } from "./use-camera";

const TICK_MS = 200;

function clock(ms: number): string {
  return `0:${String(Math.floor(ms / 1000)).padStart(2, "0")}`;
}

function RecordingTimer() {
  const [elapsed, setElapsed] = useState(0);
  useEffect(() => {
    const startedAt = performance.now();
    const timer = setInterval(
      () => setElapsed(Math.min(performance.now() - startedAt, MAX_VIDEO_MS)),
      TICK_MS,
    );
    return () => clearInterval(timer);
  }, []);
  return (
    <p className="flex items-center gap-2 rounded-full bg-red-600 px-3 py-1 text-sm font-medium tabular-nums">
      <span aria-hidden className="size-2 rounded-full bg-white" />
      {clock(elapsed)} / {clock(MAX_VIDEO_MS)}
    </p>
  );
}

/** Android's back gesture closes the camera instead of leaving the half-filled form. */
function useBackGesture(onBack: () => void) {
  const back = useEffectEvent(onBack);
  useEffect(() => {
    const Watcher = (
      window as {
        CloseWatcher?: new () => EventTarget & { destroy: () => void };
      }
    ).CloseWatcher;
    if (!Watcher) return;
    const watcher = new Watcher();
    watcher.addEventListener("close", () => back());
    return () => watcher.destroy();
  }, []);
}

function CameraScreen({
  remaining,
  status,
  onCapture,
  onClose,
}: {
  remaining: number;
  status: string;
  onCapture: (file: File) => void;
  onClose: () => void;
}) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const camera = useCamera(videoRef, onCapture);
  const [mode, setMode] = useState<CaptureMode>("photo");
  const [canRecord] = useState(() => recordingType() !== null);
  const { recording, problem } = camera;
  useBackGesture(onClose);

  return (
    <div className="flex h-full flex-col px-[env(safe-area-inset-left)]">
      <div className="flex items-center justify-between gap-2 p-3 pt-[max(0.75rem,env(safe-area-inset-top))]">
        <button
          type="button"
          aria-label="Close camera"
          onClick={onClose}
          className="flex size-11 items-center justify-center rounded-full outline-none hover:bg-white/15 focus-visible:ring-2 focus-visible:ring-white"
        >
          <X aria-hidden />
        </button>
        {recording ? (
          <RecordingTimer />
        ) : (
          !camera.hasSound &&
          !problem && (
            <p className="flex items-center gap-1 text-xs">
              <MicOff aria-hidden className="size-4" /> Videos have no sound
            </p>
          )
        )}
        <button
          type="button"
          aria-label="Switch camera"
          disabled={recording || !camera.ready}
          onClick={camera.switchCamera}
          className="flex size-11 items-center justify-center rounded-full outline-none hover:bg-white/15 focus-visible:ring-2 focus-visible:ring-white disabled:opacity-40"
        >
          <SwitchCamera aria-hidden />
        </button>
      </div>

      <div className="relative min-h-0 flex-1">
        <video
          ref={videoRef}
          autoPlay
          muted
          playsInline
          aria-label="Camera view"
          onLoadedMetadata={camera.onReady}
          className={cn(
            "size-full object-contain",
            camera.facing === "user" && "-scale-x-100",
          )}
        />
        {problem && (
          <div
            role="alert"
            className="absolute inset-0 flex flex-col items-center justify-center gap-4 bg-black p-6 text-center text-sm"
          >
            <CameraOff aria-hidden className="size-8" />
            <p className="max-w-xs">{CAMERA_PROBLEMS[problem]}</p>
            {problem !== "insecure" && problem !== "unsupported" && (
              <Button type="button" variant="secondary" onClick={camera.retry}>
                Try again
              </Button>
            )}
          </div>
        )}
      </div>

      <div className="space-y-3 p-4 pb-[max(1rem,env(safe-area-inset-bottom))]">
        <p role="status" className="min-h-5 text-center text-sm">
          {remaining <= 0 ? "You have reached the limit. " : ""}
          {status}
        </p>
        <div className="grid grid-cols-[1fr_auto_1fr] items-center gap-2">
          {canRecord ? (
            <div
              role="group"
              aria-label="Capture mode"
              className="flex flex-col items-start"
            >
              {(["photo", "video"] as const).map((m) => (
                <button
                  key={m}
                  type="button"
                  aria-pressed={mode === m}
                  disabled={recording}
                  onClick={() => setMode(m)}
                  className="min-h-11 rounded-full px-3 text-sm outline-none focus-visible:ring-2 focus-visible:ring-white disabled:opacity-40 aria-pressed:bg-white/20 aria-pressed:font-semibold"
                >
                  {m === "photo" ? "Photo" : "Video"}
                </button>
              ))}
            </div>
          ) : (
            <span />
          )}
          <ShutterButton
            mode={mode}
            recording={recording}
            disabled={
              !camera.ready || !!problem || (remaining <= 0 && !recording)
            }
            onPhoto={() => void camera.photo()}
            onStart={canRecord ? camera.record : undefined}
            onStop={camera.stop}
          />
          <Button
            type="button"
            variant="secondary"
            className="justify-self-end"
            onClick={() => camera.finish(onClose)}
          >
            Done
          </Button>
        </div>
        <p className="text-center text-xs text-white/80">
          {!canRecord
            ? "Tap for a photo."
            : mode === "photo"
              ? "Tap for a photo, hold for a video."
              : "Tap to start and stop, or hold."}
        </p>
      </div>
    </div>
  );
}

/**
 * Full-screen camera. Every capture is handed to `onCapture` at once and never saved on the
 * phone. "Done" keeps a running recording; closing discards it.
 */
export function CameraDialog({
  open,
  onOpenChange,
  ...screen
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** How many more photos or videos may be added. */
  remaining: number;
  /** Upload progress in words. */
  status: string;
  onCapture: (file: File) => void;
}) {
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Content
          aria-describedby={undefined}
          className="fixed inset-0 z-50 h-dvh bg-black text-white outline-none"
        >
          <Dialog.Title className="sr-only">Camera</Dialog.Title>
          <CameraScreen {...screen} onClose={() => onOpenChange(false)} />
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
