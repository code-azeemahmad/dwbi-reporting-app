"use client";

import { useParams } from "next/navigation";

import { IssueDetail } from "@/features/issues/detail/issue-detail";

export default function IssuePage() {
  const { id } = useParams<{ id: string }>();
  return <IssueDetail id={id} />;
}
