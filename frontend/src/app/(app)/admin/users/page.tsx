"use client";

import { Plus, Search } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { PageHeader } from "@/components/shared/page-header";
import { Pagination } from "@/components/shared/pagination";
import {
  EmptyState,
  ErrorState,
  LoadingRows,
} from "@/components/shared/states";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { UserDialog } from "@/features/admin/user-dialog";
import { useSetUserStatus, useUsers } from "@/features/users/api";
import { errorMessage } from "@/lib/api-client";
import { ROLE_LABELS } from "@/lib/labels";
import type { UserRecord } from "@/types/api";

export default function UsersPage() {
  const [page, setPage] = useState(1);
  const [q, setQ] = useState("");
  const [search, setSearch] = useState("");
  const users = useUsers(page, q);
  const setStatus = useSetUserStatus();
  const [editing, setEditing] = useState<UserRecord | null>(null);
  const [creating, setCreating] = useState(false);
  const [toggling, setToggling] = useState<UserRecord | null>(null);

  return (
    <>
      <PageHeader
        title="Users"
        description="Manage accounts, roles and department access."
        breadcrumbs={[
          { label: "Dashboard", href: "/dashboard" },
          { label: "Users" },
        ]}
        actions={
          <Button onClick={() => setCreating(true)}>
            <Plus aria-hidden /> New user
          </Button>
        }
      />
      <Card>
        <CardContent className="space-y-4">
          <form
            role="search"
            className="relative max-w-sm"
            onSubmit={(e) => {
              e.preventDefault();
              setQ(search.trim());
              setPage(1);
            }}
          >
            <label htmlFor="user-search" className="sr-only">
              Search users
            </label>
            <Search
              aria-hidden
              className="absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground"
            />
            <Input
              id="user-search"
              className="pl-8"
              placeholder="Search name or email"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </form>
          {users.isPending ? (
            <LoadingRows rows={6} label="Loading users" />
          ) : users.error ? (
            <ErrorState error={users.error} onRetry={() => users.refetch()} />
          ) : users.data.items.length === 0 ? (
            <EmptyState title="No users found" />
          ) : (
            <>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Name</TableHead>
                    <TableHead>Roles</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead>
                      <span className="sr-only">Actions</span>
                    </TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {users.data.items.map((u) => (
                    <TableRow key={u.id}>
                      <TableCell>
                        <p className="font-medium">{u.full_name}</p>
                        <p className="text-xs text-muted-foreground">
                          {u.email}
                        </p>
                      </TableCell>
                      <TableCell>
                        <div className="flex flex-wrap gap-1">
                          {u.roles.map((r) => (
                            <Badge
                              key={`${r.role}-${r.department_id}`}
                              variant="secondary"
                            >
                              {ROLE_LABELS[r.role]}
                              {r.department_name
                                ? ` · ${r.department_name}`
                                : ""}
                            </Badge>
                          ))}
                        </div>
                      </TableCell>
                      <TableCell>
                        <Badge
                          variant={u.is_active ? "outline" : "destructive"}
                        >
                          {u.is_active ? "Active" : "Deactivated"}
                        </Badge>
                      </TableCell>
                      <TableCell className="text-right whitespace-nowrap">
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => setEditing(u)}
                        >
                          Edit
                        </Button>
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => setToggling(u)}
                        >
                          {u.is_active ? "Deactivate" : "Activate"}
                        </Button>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
              <Pagination
                page={users.data.page}
                pageSize={users.data.page_size}
                total={users.data.total}
                onPageChange={setPage}
              />
            </>
          )}
        </CardContent>
      </Card>
      {creating && <UserDialog user={null} open onOpenChange={setCreating} />}
      {editing && (
        <UserDialog
          key={editing.id}
          user={editing}
          open
          onOpenChange={(open) => !open && setEditing(null)}
        />
      )}
      <ConfirmDialog
        open={toggling !== null}
        onOpenChange={(open) => !open && setToggling(null)}
        title={
          toggling?.is_active
            ? `Deactivate ${toggling?.full_name}?`
            : `Activate ${toggling?.full_name}?`
        }
        description={
          toggling?.is_active
            ? "They will be signed out and unable to sign in."
            : "They will be able to sign in again."
        }
        confirmLabel={toggling?.is_active ? "Deactivate" : "Activate"}
        destructive={!!toggling?.is_active}
        pending={setStatus.isPending}
        onConfirm={() =>
          toggling &&
          setStatus.mutate(
            { id: toggling.id, is_active: !toggling.is_active },
            {
              onSuccess: () => {
                toast.success("Account updated");
                setToggling(null);
              },
              onError: (error) => toast.error(errorMessage(error)),
            },
          )
        }
      />
    </>
  );
}
