import { ChevronRight } from "lucide-react";
import Link from "next/link";

import { cn } from "@/lib/utils";

export interface PipelineStep {
  label: string;
  hint: string;
  value: number;
  href: string;
}

/**
 * The chairman's queue as one connected strip (common region + order), so the
 * workflow is visible at a glance and each stage is one click from its filtered list.
 */
export function WorkflowPipeline({ steps }: { steps: PipelineStep[] }) {
  return (
    <ol className="grid grid-cols-2 gap-px overflow-hidden rounded-xl border bg-border shadow-xs lg:grid-cols-5 max-lg:[&>*:last-child:nth-child(odd)]:col-span-2">
      {steps.map((step, index) => {
        const isZero = step.value === 0;
        return (
          <li key={step.label} className="bg-card">
            <Link
              href={step.href}
              className="group relative flex h-full flex-col gap-1 p-4 transition-colors duration-150 hover:bg-accent/60 focus-visible:bg-accent/60 focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:outline-none focus-visible:ring-inset sm:p-5"
            >
              <span className="flex items-center gap-2 type-overline">
                <span
                  aria-hidden
                  className={cn(
                    "flex size-5 items-center justify-center rounded-full text-[0.6875rem] tracking-normal",
                    isZero
                      ? "bg-muted text-muted-foreground"
                      : "bg-primary text-primary-foreground",
                  )}
                >
                  {index + 1}
                </span>
                {step.label}
              </span>
              <span
                className={cn(
                  "type-metric",
                  isZero ? "text-muted-foreground" : "text-foreground",
                )}
              >
                {step.value}
              </span>
              <span className="text-sm text-muted-foreground">{step.hint}</span>
              <ChevronRight
                aria-hidden
                className="absolute top-4 right-4 size-4 text-muted-foreground opacity-0 transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100"
              />
            </Link>
          </li>
        );
      })}
    </ol>
  );
}
