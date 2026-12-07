import type { Metadata } from "next";
import { Suspense } from "react";

import { PageHeader } from "@/components/shared/page-header";
import { LoadingRows } from "@/components/shared/states";
import { IssueList } from "@/features/issues/issue-list";

export const metadata: Metadata = { title: "All issues" };

export default function Page() {
  return (
    <>
      <PageHeader
        title="All issues"
        description="Every issue you are authorised to see."
        breadcrumbs={[
          { label: "Dashboard", href: "/dashboard" },
          { label: "All issues" },
        ]}
      />
      <Suspense fallback={<LoadingRows rows={6} label="Loading issues" />}>
        <IssueList scope="all" />
      </Suspense>
    </>
  );
}
