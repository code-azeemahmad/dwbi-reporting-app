import { ListChecks } from "lucide-react";
import type { Metadata } from "next";
import { Suspense } from "react";

import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { LoginForm } from "@/features/auth/login-form";
import { SystemStatus } from "@/features/system/system-status";

export const metadata: Metadata = { title: "Sign in" };

export default function LoginPage() {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-6 bg-muted/40 p-4">
      <div className="flex items-center gap-2 text-primary">
        <ListChecks aria-hidden className="size-8" />
        <span className="text-2xl font-semibold">Facility Issues</span>
      </div>
      <Card className="w-full max-w-sm">
        <CardHeader>
          <h1 className="text-xl leading-none font-semibold">Sign in</h1>
          <CardDescription>
            Report and track classroom and facility issues.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Suspense fallback={<Skeleton className="h-48 w-full" />}>
            <LoginForm />
          </Suspense>
        </CardContent>
      </Card>
      <SystemStatus />
    </main>
  );
}
