import { ChevronRight, type LucideIcon } from "lucide-react";
import Link from "next/link";

import { cn } from "@/lib/utils";

export type StatTone = "neutral" | "info" | "warning" | "danger" | "success";

/**
 * A single metric. When it links to the matching filtered list it shows a chevron
 * affordance. Urgent tones calm down to neutral when the value is zero, so attention
 * goes only where there is work.
 */
export function StatCard({
  label,
  value,
  icon: Icon,
  href,
  tone = "neutral",
  hint,
}: {
  label: string;
  value: number | string;
  icon?: LucideIcon;
  href?: string;
  tone?: StatTone;
  hint?: string;
}) {
  const isZero = value === 0;
  const effectiveTone = isZero && tone !== "success" ? "neutral" : tone;
  const toneClass = {
    neutral: "tone-neutral",
    info: "tone-info",
    warning: "tone-warning",
    danger: "tone-danger",
    success: "tone-success",
  }[effectiveTone];

  const body = (
    <div
      className={cn(
        "flex h-full items-center gap-3 rounded-xl border bg-card p-4 shadow-xs sm:gap-4 sm:p-5",
        href &&
          "transition-[border-color,box-shadow] duration-150 ease-standard group-hover:border-primary/40 group-hover:shadow-sm",
      )}
    >
      {Icon && (
        <span
          className={cn(
            "hidden size-10 shrink-0 items-center justify-center rounded-lg border sm:flex",
            toneClass,
          )}
        >
          <Icon aria-hidden className="size-5" />
        </span>
      )}
      <div className="min-w-0 flex-1">
        <p
          className={cn(
            "type-metric",
            isZero ? "text-muted-foreground" : "text-foreground",
          )}
        >
          {value}
        </p>
        <p className="text-sm text-muted-foreground">{label}</p>
        {hint && <p className="mt-0.5 text-xs text-muted-foreground">{hint}</p>}
      </div>
      {href && (
        <ChevronRight
          aria-hidden
          className="size-4 shrink-0 text-muted-foreground opacity-0 transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100"
        />
      )}
    </div>
  );

  return href ? (
    <Link
      href={href}
      className="group rounded-xl focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:outline-none"
    >
      {body}
    </Link>
  ) : (
    body
  );
}
