import type { Metadata } from "next";
import { Suspense } from "react";

import { PageHeader } from "@/components/shared/page-header";
import { LoadingRows } from "@/components/shared/states";
import { IssueList } from "@/features/issues/issue-list";

export const metadata: Metadata = { title: "My reports" };

export default function Page() {
  return (
    <>
      <PageHeader
        title="My reports"
        description="Issues you have reported and their current status."
        breadcrumbs={[
          { label: "Dashboard", href: "/dashboard" },
          { label: "My reports" },
        ]}
      />
      <Suspense fallback={<LoadingRows rows={6} label="Loading issues" />}>
        <IssueList scope="mine" />
      </Suspense>
    </>
  );
}
