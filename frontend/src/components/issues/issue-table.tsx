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

/*
 * Whole rows/cards are clickable through a "stretched" real link (the ::after overlay),
 * so there is one large target per issue while screen readers still get a single,
 * well-named link instead of a clickable <tr>.
 */
const STRETCHED_LINK =
  "font-medium text-foreground after:absolute after:inset-0 after:content-[''] focus-visible:outline-none";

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
            <TableRow className="hover:bg-transparent">
              <TableHead>Issue</TableHead>
              <TableHead>Status</TableHead>
              <TableHead>Priority</TableHead>
              <TableHead>Location</TableHead>
              <TableHead className="text-right">Reported</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {issues.map((issue) => (
              <TableRow
                key={issue.id}
                className="relative focus-within:bg-muted/60 has-[a:focus-visible]:ring-2 has-[a:focus-visible]:ring-ring/50 has-[a:focus-visible]:ring-inset"
              >
                <TableCell className="min-w-48">
                  <Link href={`/issues/${issue.id}`} className={STRETCHED_LINK}>
                    {issue.title}
                  </Link>
                  <p className="font-mono text-xs whitespace-nowrap text-muted-foreground">
                    {issue.issue_number}
                  </p>
                </TableCell>
                <TableCell>
                  <div className="flex flex-wrap gap-1">
                    <StatusBadge status={issue.status} />
                    {issue.is_delayed && <DelayedBadge />}
                  </div>
                </TableCell>
                <TableCell>
                  <PriorityBadge priority={issue.priority} />
                </TableCell>
                {/* Location wraps rather than truncating: room numbers are the useful end. */}
                <TableCell className="min-w-40 text-sm">
                  <p>{issue.location}</p>
                  <p className="text-xs text-muted-foreground">
                    {issue.category_name}
                  </p>
                </TableCell>
                <TableCell className="text-right text-sm">
                  <p className="whitespace-nowrap text-muted-foreground tabular-nums">
                    {formatDate(issue.created_at)}
                  </p>
                  {showReporter && (
                    <p className="text-xs">by {issue.reporter_name}</p>
                  )}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
      <ul className="space-y-3 md:hidden">
        {issues.map((issue) => (
          <li
            key={issue.id}
            className="relative rounded-lg border bg-card p-4 transition-colors hover:border-primary/40 has-[a:focus-visible]:ring-[3px] has-[a:focus-visible]:ring-ring/50"
          >
            <div className="mb-2 flex flex-wrap gap-1">
              <StatusBadge status={issue.status} />
              <PriorityBadge priority={issue.priority} />
              {issue.is_delayed && <DelayedBadge />}
            </div>
            <Link href={`/issues/${issue.id}`} className={STRETCHED_LINK}>
              {issue.title}
            </Link>
            <p className="mt-1 text-sm text-muted-foreground">
              {issue.location} · {issue.category_name}
            </p>
            <p className="mt-1 font-mono text-xs text-muted-foreground">
              {issue.issue_number} · {formatDate(issue.created_at)}
              {showReporter && ` · ${issue.reporter_name}`}
            </p>
          </li>
        ))}
      </ul>
    </>
  );
}
