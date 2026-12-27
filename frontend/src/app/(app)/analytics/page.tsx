import type { Metadata } from "next";
import { Suspense } from "react";

import { LoadingRows } from "@/components/shared/states";
import { AnalyticsPage } from "@/features/analytics/analytics-page";

export const metadata: Metadata = { title: "Analytics" };

export default function Page() {
  return (
    <Suspense fallback={<LoadingRows rows={6} label="Loading analytics" />}>
      <AnalyticsPage />
    </Suspense>
  );
}
