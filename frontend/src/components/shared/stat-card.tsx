import type { LucideIcon } from "lucide-react";
import Link from "next/link";

import { Card } from "@/components/ui/card";
import { cn } from "@/lib/utils";

export function StatCard({
  label,
  value,
  icon: Icon,
  href,
  tone = "default",
}: {
  label: string;
  value: number | string;
  icon?: LucideIcon;
  href?: string;
  tone?: "default" | "warning" | "danger" | "success";
}) {
  const toneClass = {
    default: "text-primary bg-primary/10",
    warning: "text-amber-700 bg-amber-100",
    danger: "text-red-700 bg-red-100",
    success: "text-emerald-700 bg-emerald-100",
  }[tone];
  const body = (
    <Card className="h-full flex-row items-center gap-4 px-5 py-4 transition-colors hover:border-primary/40">
      {Icon && (
        <span
          className={cn(
            "flex size-10 shrink-0 items-center justify-center rounded-lg",
            toneClass,
          )}
        >
          <Icon aria-hidden className="size-5" />
        </span>
      )}
      <div className="min-w-0">
        <p className="text-2xl font-semibold tabular-nums">{value}</p>
        <p className="truncate text-sm text-muted-foreground">{label}</p>
      </div>
    </Card>
  );
  return href ? (
    <Link
      href={href}
      className="rounded-xl focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:outline-none"
    >
      {body}
    </Link>
  ) : (
    body
  );
}
