import type { Metadata } from "next";

import { PageHeader } from "@/components/shared/page-header";
import { IssueForm } from "@/features/issues/issue-form";

export const metadata: Metadata = { title: "Report an issue" };

export default function NewIssuePage() {
  return (
    <div className="mx-auto max-w-3xl">
      <PageHeader
        title="Report an issue"
        description="Describe the problem, where it is, and add photos or a short video."
        breadcrumbs={[
          { label: "Dashboard", href: "/dashboard" },
          { label: "Report an issue" },
        ]}
      />
      <IssueForm />
    </div>
  );
}
