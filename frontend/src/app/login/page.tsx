import { ListChecks } from "lucide-react";
import type { Metadata } from "next";
import { Suspense } from "react";

import { Skeleton } from "@/components/ui/skeleton";
import { LoginForm } from "@/features/auth/login-form";
import { SystemStatus } from "@/features/system/system-status";

export const metadata: Metadata = { title: "Sign in" };

/** What each role gets from the app, so first-time users know they are in the right place. */
const ROLE_BENEFITS = [
  {
    who: "Teachers and staff",
    what: "report a broken projector or a leak, with photos, in under a minute.",
  },
  {
    who: "Convenience officers",
    what: "review, prioritise and assign work for their department.",
  },
  {
    who: "Maintenance and chairmen",
    what: "fix and resolve issues, and see the department at a glance.",
  },
];

export default function LoginPage() {
  return (
    <div className="flex min-h-screen">
      <aside className="hidden w-[44%] max-w-xl flex-col justify-between gap-10 bg-sidebar p-12 text-sidebar-foreground lg:flex">
        <p className="flex items-center gap-2.5 text-lg font-semibold">
          <ListChecks aria-hidden className="size-6" />
          Facility Issues
        </p>
        <div className="space-y-7">
          <p className="text-3xl leading-tight font-semibold tracking-tight text-balance xl:text-4xl">
            Report it once. Follow it until it is fixed.
          </p>
          <ol className="space-y-4 text-[0.9375rem] leading-relaxed text-sidebar-foreground/85">
            {ROLE_BENEFITS.map((item, index) => (
              <li key={item.who} className="flex gap-3">
                <span
                  aria-hidden
                  className="flex size-6 shrink-0 items-center justify-center rounded-md bg-sidebar-accent text-xs font-semibold text-sidebar-primary"
                >
                  {index + 1}
                </span>
                <span>
                  <span className="font-medium text-sidebar-foreground">
                    {item.who}
                  </span>{" "}
                  {item.what}
                </span>
              </li>
            ))}
          </ol>
        </div>
        <p className="text-sm text-sidebar-foreground/75">
          University facilities
        </p>
      </aside>
      <main className="flex flex-1 flex-col items-center justify-center gap-8 bg-background p-6">
        <div className="w-full max-w-sm space-y-6">
          <p className="flex items-center gap-2 text-primary lg:hidden">
            <ListChecks aria-hidden className="size-7" />
            <span className="text-xl font-semibold">Facility Issues</span>
          </p>
          <div>
            <h1 className="type-title">Sign in</h1>
            <p className="mt-1 text-sm text-muted-foreground">
              Use your university email to report and track facility issues.
            </p>
          </div>
          <Suspense fallback={<Skeleton className="h-56 w-full" />}>
            <LoginForm />
          </Suspense>
          <p className="text-sm text-muted-foreground">
            Trouble signing in? Contact your system administrator.
          </p>
        </div>
        <SystemStatus />
      </main>
    </div>
  );
}
