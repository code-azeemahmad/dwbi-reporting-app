"use client";

import { BellOff, CheckCheck } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { PageHeader } from "@/components/shared/page-header";
import { SectionCard } from "@/components/shared/section-card";
import { Pagination } from "@/components/shared/pagination";
import {
  EmptyState,
  ErrorState,
  LoadingRows,
} from "@/components/shared/states";
import { Button } from "@/components/ui/button";
import {
  useMarkAllRead,
  useMarkRead,
  useNotifications,
} from "@/features/notifications/api";
import { groupByDay } from "@/features/notifications/group";
import { formatDateTime } from "@/lib/labels";
import { cn } from "@/lib/utils";

export default function NotificationsPage() {
  const [page, setPage] = useState(1);
  const [unreadOnly, setUnreadOnly] = useState(false);
  const list = useNotifications(page, unreadOnly);
  const markRead = useMarkRead();
  const markAll = useMarkAllRead();

  return (
    <>
      <PageHeader
        title="Notifications"
        breadcrumbs={[
          { label: "Dashboard", href: "/dashboard" },
          { label: "Notifications" },
        ]}
        description="Updates about issues you report, manage or fix."
        actions={
          <Button
            variant="outline"
            onClick={() => markAll.mutate()}
            disabled={markAll.isPending}
          >
            <CheckCheck aria-hidden /> Mark all as read
          </Button>
        }
      />
      <div className="space-y-4">
        <fieldset className="inline-flex rounded-lg bg-muted p-1">
          <legend className="sr-only">Show</legend>
          {(
            [
              [false, "All"],
              [true, "Unread"],
            ] as const
          ).map(([value, label]) => (
            <label
              key={label}
              className={cn(
                "flex h-10 cursor-pointer items-center rounded-md px-4 text-sm font-medium text-muted-foreground transition-colors duration-150 ease-standard has-[:focus-visible]:ring-[3px] has-[:focus-visible]:ring-ring/50 mouse:h-8",
                unreadOnly === value && "bg-card text-foreground shadow-xs",
              )}
            >
              <input
                type="radio"
                name="notification-filter"
                className="sr-only"
                checked={unreadOnly === value}
                onChange={() => {
                  setUnreadOnly(value);
                  setPage(1);
                }}
              />
              {label}
            </label>
          ))}
        </fieldset>
        {list.isPending ? (
          <LoadingRows rows={5} label="Loading notifications" />
        ) : list.error ? (
          <ErrorState error={list.error} onRetry={() => list.refetch()} />
        ) : list.data.items.length === 0 ? (
          <EmptyState
            icon={BellOff}
            title={
              unreadOnly ? "You are all caught up" : "No notifications yet"
            }
            description={
              unreadOnly
                ? "There are no unread notifications."
                : "Updates about issues you report or handle will appear here."
            }
          />
        ) : (
          <>
            {groupByDay(list.data.items).map((group) => (
              <SectionCard
                key={group.label}
                title={group.label}
                bodyClassName="px-0 pt-1 pb-1 sm:px-0 sm:pb-1"
              >
                <ul className="divide-y">
                  {group.items.map((n) => (
                    <li
                      key={n.id}
                      className={cn(
                        "relative flex flex-col gap-2 px-4 py-3 sm:flex-row sm:items-start sm:justify-between sm:px-5",
                        !n.is_read && "bg-primary/[0.04]",
                      )}
                    >
                      <div className="flex min-w-0 gap-3">
                        <span
                          aria-hidden
                          className={cn(
                            "mt-2 size-2 shrink-0 rounded-full",
                            n.is_read ? "bg-transparent" : "bg-primary",
                          )}
                        />
                        <div className="min-w-0">
                          <p
                            className={cn(
                              "text-sm",
                              n.is_read ? "font-normal" : "font-semibold",
                            )}
                          >
                            {!n.is_read && (
                              <span className="sr-only">Unread: </span>
                            )}
                            {n.issue_id ? (
                              <Link
                                href={`/issues/${n.issue_id}`}
                                className="text-foreground hover:text-primary hover:underline"
                                onClick={() =>
                                  !n.is_read && markRead.mutate(n.id)
                                }
                              >
                                {n.title}
                              </Link>
                            ) : (
                              n.title
                            )}
                          </p>
                          <p className="text-sm text-muted-foreground">
                            {n.message}
                          </p>
                          <time
                            className="text-xs text-muted-foreground"
                            dateTime={n.created_at}
                          >
                            {formatDateTime(n.created_at)}
                          </time>
                        </div>
                      </div>
                      {!n.is_read && (
                        <Button
                          variant="ghost"
                          size="sm"
                          className="self-start max-sm:ml-2"
                          onClick={() => markRead.mutate(n.id)}
                        >
                          Mark read
                        </Button>
                      )}
                    </li>
                  ))}
                </ul>
              </SectionCard>
            ))}
            <Pagination
              page={list.data.page}
              pageSize={list.data.page_size}
              total={list.data.total}
              onPageChange={setPage}
            />
          </>
        )}
      </div>
    </>
  );
}
