"use client";

import { FilePlus2, Search, SearchX, SlidersHorizontal, X } from "lucide-react";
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
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/native-select";
import {
  Sheet,
  SheetContent,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import { useCategories } from "@/features/organization/api";
import {
  PRIORITIES,
  PRIORITY_LABELS,
  STATUS_LABELS,
  STATUS_ORDER,
} from "@/lib/labels";
import type { IssuePriority, IssueStatus } from "@/types/api";

import { useIssues, type IssueQuery } from "./api";
import {
  activeFilterChips,
  CLEARABLE_FILTERS,
  type FilterChip,
  type QueryPatch,
} from "./filter-chips";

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
): [IssueQuery, (patch: QueryPatch) => void] {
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
  const update = (patch: QueryPatch) => {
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
        placeholder="Search title or number"
        className="pl-8"
        value={text}
        onChange={(e) => setText(e.target.value)}
        onBlur={() => text.trim() !== value && onSearch(text.trim())}
      />
    </form>
  );
}

interface FilterFieldsProps {
  query: IssueQuery;
  update: (patch: QueryPatch) => void;
  categories: { id: string; name: string }[] | undefined;
  /** Prefix for element ids, so the inline row and the mobile sheet never clash. */
  idPrefix: string;
}

function FilterFields({
  query,
  update,
  categories,
  idPrefix,
}: FilterFieldsProps) {
  const id = (name: string) => `${idPrefix}-${name}`;
  return (
    <>
      <div className="space-y-1.5">
        <Label htmlFor={id("status")} className="text-xs text-muted-foreground">
          Status
        </Label>
        <NativeSelect
          id={id("status")}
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
      <div className="space-y-1.5">
        <Label
          htmlFor={id("priority")}
          className="text-xs text-muted-foreground"
        >
          Priority
        </Label>
        <NativeSelect
          id={id("priority")}
          value={query.priority?.length === 1 ? query.priority[0] : ""}
          onChange={(e) => update({ priority: e.target.value || null })}
        >
          <option value="">
            {query.priority && query.priority.length > 1
              ? "Several priorities"
              : "Any priority"}
          </option>
          {PRIORITIES.map((p) => (
            <option key={p} value={p}>
              {PRIORITY_LABELS[p]}
            </option>
          ))}
        </NativeSelect>
      </div>
      <div className="space-y-1.5">
        <Label
          htmlFor={id("category")}
          className="text-xs text-muted-foreground"
        >
          Category
        </Label>
        <NativeSelect
          id={id("category")}
          value={query.category_id ?? ""}
          onChange={(e) => update({ category_id: e.target.value || null })}
        >
          <option value="">Any category</option>
          {categories?.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </NativeSelect>
      </div>
      <div className="space-y-1.5">
        <Label htmlFor={id("sort")} className="text-xs text-muted-foreground">
          Sort by
        </Label>
        <NativeSelect
          id={id("sort")}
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
      <label className="flex min-h-11 items-center gap-2 text-sm sm:min-h-10">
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
    </>
  );
}

function MobileFilters(
  props: Omit<FilterFieldsProps, "idPrefix"> & {
    count: number;
    total: number | undefined;
  },
) {
  const [open, setOpen] = useState(false);
  const { count, total, ...fieldProps } = props;
  return (
    <Sheet open={open} onOpenChange={setOpen}>
      <SheetTrigger asChild>
        <Button variant="outline" className="md:hidden">
          <SlidersHorizontal aria-hidden />
          Filters
          {count > 0 && (
            <span className="flex size-5 items-center justify-center rounded-full bg-primary text-xs text-primary-foreground">
              {count}
            </span>
          )}
        </Button>
      </SheetTrigger>
      <SheetContent
        side="bottom"
        closeLabel="Close filters"
        className="p-4 pb-6"
      >
        <SheetTitle className="type-heading">Filters</SheetTitle>
        <div className="grid gap-4">
          <FilterFields {...fieldProps} idPrefix="sheet" />
        </div>
        <div className="flex gap-2">
          <Button
            variant="outline"
            className="flex-1"
            onClick={() => fieldProps.update(CLEARABLE_FILTERS)}
          >
            Clear all
          </Button>
          <Button className="flex-[2]" onClick={() => setOpen(false)}>
            {total === undefined
              ? "Show results"
              : `Show ${total} issue${total === 1 ? "" : "s"}`}
          </Button>
        </div>
      </SheetContent>
    </Sheet>
  );
}

function ActiveFilters({
  chips,
  onRemove,
  onClearAll,
}: {
  chips: FilterChip[];
  onRemove: (chip: FilterChip) => void;
  onClearAll: () => void;
}) {
  if (chips.length === 0) return null;
  return (
    <ul
      aria-label="Active filters"
      className="flex flex-wrap items-center gap-2"
    >
      {chips.map((chip) => (
        <li key={chip.key}>
          <button
            type="button"
            onClick={() => onRemove(chip)}
            aria-label={`Remove filter: ${chip.label}`}
            className="inline-flex h-8 items-center gap-1.5 rounded-full border py-0 pr-2 pl-3 text-sm font-medium tone-neutral transition-colors duration-150 ease-standard hover:bg-muted focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:outline-none"
          >
            {chip.label}
            <X aria-hidden className="size-3.5" />
          </button>
        </li>
      ))}
      <li>
        <Button variant="link" size="sm" className="px-1" onClick={onClearAll}>
          Clear all
        </Button>
      </li>
    </ul>
  );
}

export function IssueList({ scope }: { scope: ListScope }) {
  const [query, update] = useUrlQuery(scope);
  const { data, error, isPending, isFetching, refetch } = useIssues(query);
  const categories = useCategories();
  const chips = activeFilterChips(
    query,
    (id) => categories.data?.find((c) => c.id === id)?.name,
  );
  const hasFilters = chips.length > 0;
  const filterCount = chips.filter((c) => c.key !== "q").length;
  const fieldProps = { query, update, categories: categories.data };

  return (
    <div className="space-y-4">
      <div className="space-y-3 rounded-xl border bg-card p-4 shadow-xs">
        <div className="flex items-center gap-2">
          <SearchBox
            key={query.q ?? ""}
            value={query.q ?? ""}
            onSearch={(q) => update({ q: q || null })}
          />
          <MobileFilters
            {...fieldProps}
            count={filterCount}
            total={data?.total}
          />
        </div>
        <div className="hidden items-end gap-3 md:grid md:grid-cols-3 lg:grid-cols-5">
          <FilterFields {...fieldProps} idPrefix="f" />
        </div>
        <div className="flex flex-wrap items-center gap-x-3 gap-y-2 border-t pt-3">
          <ActiveFilters
            chips={chips}
            onRemove={(chip) => update(chip.remove)}
            onClearAll={() => update(CLEARABLE_FILTERS)}
          />
          <span
            aria-live="polite"
            className="ml-auto text-sm text-muted-foreground"
          >
            {isFetching
              ? "Updating…"
              : data
                ? `${data.total} issue${data.total === 1 ? "" : "s"}`
                : ""}
          </span>
        </div>
      </div>

      {isPending ? (
        <LoadingRows rows={6} label="Loading issues" />
      ) : error ? (
        <ErrorState error={error} onRetry={() => refetch()} />
      ) : data.items.length === 0 ? (
        <EmptyState
          icon={hasFilters ? SearchX : undefined}
          title={hasFilters ? "No issues match these filters" : "No issues yet"}
          description={
            hasFilters
              ? "Try removing a filter, or clear them all."
              : scope === "mine"
                ? "Issues you report will appear here, with their progress."
                : scope === "assigned"
                  ? "Issues assigned to you will appear here."
                  : undefined
          }
          action={
            hasFilters ? (
              <Button
                variant="outline"
                onClick={() => update(CLEARABLE_FILTERS)}
              >
                Clear filters
              </Button>
            ) : scope === "mine" ? (
              <Button asChild>
                <Link href="/issues/new">
                  <FilePlus2 aria-hidden /> Report an issue
                </Link>
              </Button>
            ) : undefined
          }
        />
      ) : (
        <div className="md:rounded-xl md:border md:bg-card md:shadow-xs">
          <IssueTable issues={data.items} showReporter={scope !== "mine"} />
          {data.total > data.page_size && (
            <div className="md:border-t md:px-3 md:pb-3">
              <Pagination
                page={data.page}
                pageSize={data.page_size}
                total={data.total}
                onPageChange={(page) => update({ page: String(page) })}
              />
            </div>
          )}
        </div>
      )}
    </div>
  );
}
