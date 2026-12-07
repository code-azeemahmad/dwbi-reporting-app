"use client";

import { FilePlus2, Search, X } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";

import { IssueTable } from "@/components/issues/issue-table";
import { Pagination } from "@/components/shared/pagination";
import {
  EmptyState,
  ErrorState,
  LoadingRows,
} from "@/components/shared/states";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { useCategories } from "@/features/organization/api";
import {
  PRIORITIES,
  PRIORITY_LABELS,
  STATUS_LABELS,
  STATUS_ORDER,
} from "@/lib/labels";
import type { IssuePriority, IssueStatus } from "@/types/api";

import { useIssues, type IssueQuery } from "./api";

const PAGE_SIZE = 20;
const SORT_OPTIONS = [
  { value: "-created_at", label: "Newest first" },
  { value: "created_at", label: "Oldest first" },
  { value: "-updated_at", label: "Recently updated" },
  { value: "-priority", label: "Highest priority" },
];

export type ListScope = "all" | "mine" | "assigned";

function useUrlQuery(
  scope: ListScope,
): [IssueQuery, (patch: Record<string, string | string[] | null>) => void] {
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const query: IssueQuery = {
    page: Number(params.get("page") ?? 1) || 1,
    page_size: PAGE_SIZE,
    status: params.getAll("status") as IssueStatus[],
    priority: params.getAll("priority") as IssuePriority[],
    category_id: params.get("category_id") ?? undefined,
    q: params.get("q") ?? undefined,
    delayed: params.get("delayed") === "true" || undefined,
    sort: params.get("sort") ?? "-created_at",
    reported_by_me: scope === "mine" || undefined,
    assigned_to_me: scope === "assigned" || undefined,
  };
  const update = (patch: Record<string, string | string[] | null>) => {
    const next = new URLSearchParams(params.toString());
    for (const [key, value] of Object.entries(patch)) {
      next.delete(key);
      for (const v of Array.isArray(value) ? value : value ? [value] : [])
        next.append(key, v);
    }
    if (!("page" in patch)) next.delete("page");
    router.replace(`${pathname}?${next.toString()}`, { scroll: false });
  };
  return [query, update];
}

function SearchBox({
  value,
  onSearch,
}: {
  value: string;
  onSearch: (q: string) => void;
}) {
  const [text, setText] = useState(value);
  return (
    <form
      role="search"
      className="relative flex-1"
      onSubmit={(e) => {
        e.preventDefault();
        onSearch(text.trim());
      }}
    >
      <label htmlFor="issue-search" className="sr-only">
        Search issues
      </label>
      <Search
        aria-hidden
        className="absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground"
      />
      <Input
        id="issue-search"
        placeholder="Search title, description or number"
        className="pl-8"
        value={text}
        onChange={(e) => setText(e.target.value)}
        onBlur={() => text.trim() !== value && onSearch(text.trim())}
      />
    </form>
  );
}

export function IssueList({ scope }: { scope: ListScope }) {
  const [query, update] = useUrlQuery(scope);
  const { data, error, isPending, isFetching, refetch } = useIssues(query);
  const categories = useCategories();
  const hasFilters =
    !!query.status?.length ||
    !!query.priority?.length ||
    !!query.category_id ||
    !!query.q ||
    !!query.delayed;

  return (
    <Card>
      <CardContent className="space-y-4">
        <div className="flex flex-col gap-2 lg:flex-row lg:items-center">
          <SearchBox
            key={query.q ?? ""}
            value={query.q ?? ""}
            onSearch={(q) => update({ q: q || null })}
          />
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 lg:flex">
            <div className="lg:w-40">
              <label htmlFor="f-status" className="sr-only">
                Status
              </label>
              <NativeSelect
                id="f-status"
                value={query.status?.length === 1 ? query.status[0] : ""}
                onChange={(e) => update({ status: e.target.value || null })}
              >
                <option value="">
                  {query.status && query.status.length > 1
                    ? "Several statuses"
                    : "Any status"}
                </option>
                {STATUS_ORDER.map((s) => (
                  <option key={s} value={s}>
                    {STATUS_LABELS[s]}
                  </option>
                ))}
              </NativeSelect>
            </div>
            <div className="lg:w-36">
              <label htmlFor="f-priority" className="sr-only">
                Priority
              </label>
              <NativeSelect
                id="f-priority"
                value={query.priority?.[0] ?? ""}
                onChange={(e) => update({ priority: e.target.value || null })}
              >
                <option value="">Any priority</option>
                {PRIORITIES.map((p) => (
                  <option key={p} value={p}>
                    {PRIORITY_LABELS[p]}
                  </option>
                ))}
              </NativeSelect>
            </div>
            <div className="lg:w-44">
              <label htmlFor="f-category" className="sr-only">
                Category
              </label>
              <NativeSelect
                id="f-category"
                value={query.category_id ?? ""}
                onChange={(e) =>
                  update({ category_id: e.target.value || null })
                }
              >
                <option value="">Any category</option>
                {categories.data?.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </NativeSelect>
            </div>
            <div className="lg:w-44">
              <label htmlFor="f-sort" className="sr-only">
                Sort by
              </label>
              <NativeSelect
                id="f-sort"
                value={query.sort}
                onChange={(e) => update({ sort: e.target.value })}
              >
                {SORT_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </NativeSelect>
            </div>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              className="size-4 accent-primary"
              checked={!!query.delayed}
              onChange={(e) =>
                update({ delayed: e.target.checked ? "true" : null })
              }
            />
            Delayed only
          </label>
          {hasFilters && (
            <Button
              variant="ghost"
              size="sm"
              onClick={() =>
                update({
                  status: null,
                  priority: null,
                  category_id: null,
                  q: null,
                  delayed: null,
                })
              }
            >
              <X aria-hidden /> Clear filters
            </Button>
          )}
          <span aria-live="polite" className="ml-auto text-muted-foreground">
            {isFetching
              ? "Updating…"
              : data
                ? `${data.total} issue${data.total === 1 ? "" : "s"}`
                : ""}
          </span>
        </div>

        {isPending ? (
          <LoadingRows rows={6} label="Loading issues" />
        ) : error ? (
          <ErrorState error={error} onRetry={() => refetch()} />
        ) : data.items.length === 0 ? (
          <EmptyState
            title={
              hasFilters ? "No issues match these filters" : "No issues yet"
            }
            description={
              scope === "mine" && !hasFilters
                ? "Issues you report will appear here."
                : undefined
            }
            action={
              scope === "mine" && !hasFilters ? (
                <Button asChild>
                  <Link href="/issues/new">
                    <FilePlus2 aria-hidden /> Report an issue
                  </Link>
                </Button>
              ) : undefined
            }
          />
        ) : (
          <>
            <IssueTable issues={data.items} showReporter={scope !== "mine"} />
            <Pagination
              page={data.page}
              pageSize={data.page_size}
              total={data.total}
              onPageChange={(page) => update({ page: String(page) })}
            />
          </>
        )}
      </CardContent>
    </Card>
  );
}
