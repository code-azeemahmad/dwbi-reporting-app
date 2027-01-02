import type { Metadata } from "next";
import { Suspense } from "react";

import { LoadingRows } from "@/components/shared/states";
import { IssueList } from "@/features/issues/issue-list";
import { IssuesHeader } from "@/features/issues/issues-header";

export const metadata: Metadata = { title: "Issues" };

export default function Page() {
  return (
    <>
      <IssuesHeader />
      <Suspense fallback={<LoadingRows rows={6} label="Loading issues" />}>
        <IssueList scope="all" />
      </Suspense>
    </>
  );
}
