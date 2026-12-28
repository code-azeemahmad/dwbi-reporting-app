"use client";

import * as React from "react";

import { cn } from "@/lib/utils";

// Browsers report fractions of a pixel, so "at the end" needs a little slack.
const SLACK_PX = 2;

interface HiddenSides {
  left: boolean;
  right: boolean;
}

function hiddenSides(el: HTMLElement): HiddenSides {
  return {
    left: el.scrollLeft > SLACK_PX,
    right: el.scrollLeft + el.clientWidth < el.scrollWidth - SLACK_PX,
  };
}

/** Which sides of a sideways-scrolling element have more content out of sight. */
function useHiddenSides(ref: React.RefObject<HTMLElement | null>) {
  const [sides, setSides] = React.useState<HiddenSides>({
    left: false,
    right: false,
  });
  React.useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const update = () =>
      setSides((previous) => {
        const next = hiddenSides(el);
        return next.left === previous.left && next.right === previous.right
          ? previous
          : next;
      });
    el.addEventListener("scroll", update, { passive: true });
    // Reports once at the start, then whenever the box or its content changes size.
    const observer =
      typeof ResizeObserver === "undefined" ? null : new ResizeObserver(update);
    observer?.observe(el);
    for (const child of Array.from(el.children)) observer?.observe(child);
    return () => {
      el.removeEventListener("scroll", update);
      observer?.disconnect();
    };
  }, [ref]);
  return sides;
}

// Below z-10: a sticky first column stays readable and covers the shadow on its side.
const FADE =
  "pointer-events-none absolute inset-y-0 z-5 w-6 from-foreground/15 to-transparent print:hidden";

/**
 * Content that may be wider than the screen. It scrolls sideways inside its own box, with
 * a shadow on each side that has more: phones show no scroll bar until it moves.
 */
export function ScrollArea({
  className,
  wrapperClassName,
  leftShadow = true,
  ref,
  ...props
}: React.ComponentProps<"div"> & {
  wrapperClassName?: string;
  /** Off when a first column with gaps between its cells stays in place. */
  leftShadow?: boolean;
}) {
  const own = React.useRef<HTMLDivElement>(null);
  React.useImperativeHandle(ref, () => own.current as HTMLDivElement);
  const { left, right } = useHiddenSides(own);
  return (
    <div className={cn("relative w-full min-w-0", wrapperClassName)}>
      <div
        ref={own}
        className={cn(
          "relative overflow-x-auto print:overflow-visible",
          className,
        )}
        {...props}
      />
      {left && leftShadow && (
        <span
          aria-hidden
          data-testid="more-left"
          className={cn(FADE, "left-0 bg-linear-to-r")}
        />
      )}
      {right && (
        <span
          aria-hidden
          data-testid="more-right"
          className={cn(FADE, "right-0 bg-linear-to-l")}
        />
      )}
    </div>
  );
}
