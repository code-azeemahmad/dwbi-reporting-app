import type { Metadata } from "next";
import { Suspense } from "react";

import { PageHeader } from "@/components/shared/page-header";
import { LoadingRows } from "@/components/shared/states";
import { IssueList } from "@/features/issues/issue-list";

export const metadata: Metadata = { title: "My assignments" };

export default function Page() {
  return (
    <>
      <PageHeader
        title="My assignments"
        description="Issues currently assigned to you."
        breadcrumbs={[
          { label: "Dashboard", href: "/dashboard" },
          { label: "My assignments" },
        ]}
      />
      <Suspense fallback={<LoadingRows rows={6} label="Loading issues" />}>
        <IssueList scope="assigned" />
      </Suspense>
    </>
  );
}
