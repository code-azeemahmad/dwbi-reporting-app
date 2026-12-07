import Link from "next/link";

import {
  DelayedBadge,
  PriorityBadge,
  StatusBadge,
} from "@/components/shared/status-badge";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { formatDate } from "@/lib/labels";
import type { IssueListItem } from "@/types/api";

/** Issue list: a table on wide screens and stacked cards on narrow screens. */
export function IssueTable({
  issues,
  showReporter = true,
}: {
  issues: IssueListItem[];
  showReporter?: boolean;
}) {
  return (
    <>
      <div className="hidden md:block">
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Issue</TableHead>
              <TableHead>Location</TableHead>
              <TableHead>Category</TableHead>
              <TableHead>Priority</TableHead>
              <TableHead>Status</TableHead>
              {showReporter && <TableHead>Reporter</TableHead>}
              <TableHead>Reported</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {issues.map((issue) => (
              <TableRow key={issue.id}>
                <TableCell className="max-w-72">
                  <Link
                    href={`/issues/${issue.id}`}
                    className="font-medium text-primary hover:underline"
                  >
                    {issue.title}
                  </Link>
                  <p className="text-xs text-muted-foreground">
                    {issue.issue_number}
                  </p>
                </TableCell>
                <TableCell className="text-sm">{issue.location}</TableCell>
                <TableCell className="text-sm">{issue.category_name}</TableCell>
                <TableCell>
                  <PriorityBadge priority={issue.priority} />
                </TableCell>
                <TableCell>
                  <div className="flex flex-wrap gap-1">
                    <StatusBadge status={issue.status} />
                    {issue.is_delayed && <DelayedBadge />}
                  </div>
                </TableCell>
                {showReporter && (
                  <TableCell className="text-sm">
                    {issue.reporter_name}
                  </TableCell>
                )}
                <TableCell className="text-sm whitespace-nowrap">
                  {formatDate(issue.created_at)}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
      <ul className="space-y-3 md:hidden">
        {issues.map((issue) => (
          <li key={issue.id} className="rounded-lg border bg-card p-4">
            <Link
              href={`/issues/${issue.id}`}
              className="font-medium text-primary hover:underline"
            >
              {issue.title}
            </Link>
            <p className="text-xs text-muted-foreground">
              {issue.issue_number} · {formatDate(issue.created_at)}
            </p>
            <p className="mt-1 text-sm">
              {issue.location} · {issue.category_name}
            </p>
            <div className="mt-2 flex flex-wrap gap-1">
              <StatusBadge status={issue.status} />
              <PriorityBadge priority={issue.priority} />
              {issue.is_delayed && <DelayedBadge />}
            </div>
          </li>
        ))}
      </ul>
    </>
  );
}
