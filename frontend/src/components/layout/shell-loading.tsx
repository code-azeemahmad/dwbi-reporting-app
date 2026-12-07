import { Skeleton } from "@/components/ui/skeleton";

/** Full-page placeholder shown while the session is checked. Has visible text so it never reads as a blank page. */
export function ShellLoading() {
  return (
    <div role="status" aria-live="polite" className="flex min-h-screen">
      <Skeleton className="hidden w-64 rounded-none md:block" />
      <div className="flex-1 space-y-4 p-8">
        <p className="text-sm text-muted-foreground">
          Loading Facility Issues…
        </p>
        <Skeleton className="h-8 w-64" />
        <Skeleton className="h-40 w-full" />
      </div>
    </div>
  );
}
