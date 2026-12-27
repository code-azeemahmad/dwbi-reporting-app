import { useEffect, useRef } from "react";

import { cn } from "@/lib/utils";

/** A press shorter than this is a tap. */
export const HOLD_MS = 300;

/** Browsers send the click of a press well within this time after the release. */
const PRESS_CLICK_MS = 500;

export type CaptureMode = "photo" | "video";

/**
 * One button: tap for a photo, hold for a video. In video mode a tap starts and the next
 * tap stops, so recording also works without holding (keyboard, screen reader).
 */
export function ShutterButton({
  mode,
  recording,
  disabled,
  onPhoto,
  onStart,
  onStop,
}: {
  mode: CaptureMode;
  recording: boolean;
  disabled: boolean;
  onPhoto: () => void;
  /** Left out when the browser cannot record: every press is then a photo. */
  onStart?: () => void;
  onStop: () => void;
}) {
  const holdTimer = useRef<ReturnType<typeof setTimeout> | undefined>(
    undefined,
  );
  const pressed = useRef(false);
  const holding = useRef(false);
  const releasedAt = useRef(-Infinity);

  useEffect(() => () => clearTimeout(holdTimer.current), []);

  const activate = () => {
    if (recording) onStop();
    else if (mode === "photo") onPhoto();
    else onStart?.();
  };

  const press = (event: React.PointerEvent<HTMLButtonElement>) => {
    if (event.button !== 0) return;
    // Keep receiving the release when the finger slides off the button.
    event.currentTarget.setPointerCapture?.(event.pointerId);
    pressed.current = true;
    holding.current = false;
    if (recording || !onStart) return;
    holdTimer.current = setTimeout(() => {
      holding.current = true;
      onStart();
    }, HOLD_MS);
  };

  const release = (cancelled: boolean) => {
    if (!pressed.current) return;
    pressed.current = false;
    clearTimeout(holdTimer.current);
    // After a hold only stop, even if the time limit already ended the recording.
    if (holding.current) onStop();
    else if (!cancelled) activate();
    holding.current = false;
  };

  const label = recording
    ? "Stop recording"
    : mode === "photo"
      ? "Take photo"
      : "Start recording";

  return (
    <button
      type="button"
      aria-label={label}
      disabled={disabled}
      onPointerDown={press}
      onPointerUp={(event) => {
        releasedAt.current = event.timeStamp;
        release(false);
      }}
      onPointerCancel={() => release(true)}
      onClick={(event) => {
        // The click that follows a press was handled above. One without a press comes
        // from the keyboard or a screen reader.
        if (event.timeStamp - releasedAt.current > PRESS_CLICK_MS) activate();
      }}
      // A long press must record, not open the phone's menu or select text.
      onContextMenu={(event) => event.preventDefault()}
      className="flex size-20 shrink-0 touch-none items-center justify-center rounded-full border-4 border-white outline-none select-none [-webkit-touch-callout:none] focus-visible:ring-4 focus-visible:ring-sky-400 disabled:opacity-40"
    >
      <span
        aria-hidden
        className={cn(
          "transition-all duration-150 motion-reduce:transition-none",
          recording
            ? "size-8 rounded-md bg-red-600"
            : cn(
                "size-15 rounded-full",
                mode === "photo" ? "bg-white" : "bg-red-600",
              ),
        )}
      />
    </button>
  );
}
