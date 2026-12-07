"use client";

import { BellOff, CheckCheck } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { PageHeader } from "@/components/shared/page-header";
import { Pagination } from "@/components/shared/pagination";
import {
  EmptyState,
  ErrorState,
  LoadingRows,
} from "@/components/shared/states";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import {
  useMarkAllRead,
  useMarkRead,
  useNotifications,
} from "@/features/notifications/api";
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
      <Card>
        <CardContent className="space-y-4">
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              className="size-4 accent-primary"
              checked={unreadOnly}
              onChange={(e) => {
                setUnreadOnly(e.target.checked);
                setPage(1);
              }}
            />
            Unread only
          </label>
          {list.isPending ? (
            <LoadingRows rows={5} label="Loading notifications" />
          ) : list.error ? (
            <ErrorState error={list.error} onRetry={() => list.refetch()} />
          ) : list.data.items.length === 0 ? (
            <EmptyState icon={BellOff} title="No notifications" />
          ) : (
            <>
              <ul className="divide-y rounded-lg border">
                {list.data.items.map((n) => (
                  <li
                    key={n.id}
                    className={cn(
                      "flex flex-col gap-1 p-4 sm:flex-row sm:items-start sm:justify-between",
                      !n.is_read && "bg-primary/5",
                    )}
                  >
                    <div className="min-w-0">
                      <p className="font-medium">
                        {!n.is_read && (
                          <span className="sr-only">Unread: </span>
                        )}
                        {n.issue_id ? (
                          <Link
                            href={`/issues/${n.issue_id}`}
                            className="text-primary hover:underline"
                            onClick={() => !n.is_read && markRead.mutate(n.id)}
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
                    {!n.is_read && (
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => markRead.mutate(n.id)}
                      >
                        Mark read
                      </Button>
                    )}
                  </li>
                ))}
              </ul>
              <Pagination
                page={list.data.page}
                pageSize={list.data.page_size}
                total={list.data.total}
                onPageChange={setPage}
              />
            </>
          )}
        </CardContent>
      </Card>
    </>
  );
}
