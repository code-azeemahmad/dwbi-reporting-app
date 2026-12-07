import { Suspense } from "react";

import { AppShell } from "@/components/layout/app-shell";
import { ShellLoading } from "@/components/layout/shell-loading";

export default function AuthenticatedLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  // The shell reads the URL and the session on the client, so it streams in after the static shell.
  return (
    <Suspense fallback={<ShellLoading />}>
      <AppShell>{children}</AppShell>
    </Suspense>
  );
}
