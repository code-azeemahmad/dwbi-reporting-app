import { useId } from "react";

import { cn } from "@/lib/utils";

/**
 * A titled content section on a card surface. One heading style, one padding rhythm,
 * and an optional action (e.g. "View all") aligned with the title.
 */
export function SectionCard({
  title,
  description,
  action,
  children,
  className,
  bodyClassName,
  step,
}: {
  title: string;
  /** Shows a numbered marker, for multi-part forms read in order. */
  step?: number;
  description?: string;
  action?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
  bodyClassName?: string;
}) {
  const headingId = useId();
  return (
    <section
      aria-labelledby={headingId}
      className={cn(
        "rounded-xl border bg-card text-card-foreground shadow-xs",
        className,
      )}
    >
      {/* The action drops below the title when both do not fit (narrow phones). */}
      <div className="flex flex-wrap items-start justify-between gap-x-3 gap-y-2 px-4 pt-4 sm:px-5 sm:pt-5">
        <div className="min-w-0 flex-1 basis-32">
          <h2 id={headingId} className="flex items-center gap-2.5 type-heading">
            {step !== undefined && (
              <span
                aria-hidden
                className="flex size-6 shrink-0 items-center justify-center rounded-full bg-primary text-xs font-semibold text-primary-foreground"
              >
                {step}
              </span>
            )}
            {title}
          </h2>
          {description && (
            <p
              className={cn(
                "mt-0.5 text-sm text-muted-foreground",
                step !== undefined && "sm:pl-8.5",
              )}
            >
              {description}
            </p>
          )}
        </div>
        {action && <div className="max-w-full shrink-0">{action}</div>}
      </div>
      <div className={cn("px-4 pt-3 pb-4 sm:px-5 sm:pb-5", bodyClassName)}>
        {children}
      </div>
    </section>
  );
}
