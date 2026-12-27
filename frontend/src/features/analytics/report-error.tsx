import { DatabaseZap } from "lucide-react";
import Link from "next/link";

import { EmptyState, ErrorState } from "@/components/shared/states";
import { Button } from "@/components/ui/button";

import { isUnavailable } from "./api";

export function ReportError({
  error,
  onRetry,
}: {
  error: unknown;
  onRetry: () => void;
}) {
  if (!isUnavailable(error)) {
    return <ErrorState error={error} onRetry={onRetry} />;
  }
  return (
    <EmptyState
      icon={DatabaseZap}
      title="Analytics is not available right now"
      description="These pages read a separate data warehouse that cannot be reached or has not been filled yet. Issues and your dashboard are not affected."
      action={
        <div className="flex flex-wrap justify-center gap-2">
          <Button variant="outline" onClick={onRetry}>
            Try again
          </Button>
          <Button asChild variant="ghost">
            <Link href="/dashboard">Go to the dashboard</Link>
          </Button>
        </div>
      }
    />
  );
}
