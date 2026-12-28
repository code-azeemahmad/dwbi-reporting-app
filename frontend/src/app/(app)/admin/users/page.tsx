"use client";

import {
  Ban,
  MoreHorizontal,
  Pencil,
  Plus,
  RotateCcw,
  Search,
} from "lucide-react";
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
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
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

function UserRoles({ user }: { user: UserRecord }) {
  return (
    <ul className="space-y-1 text-sm">
      {user.roles.map((r) => (
        <li key={`${r.role}-${r.department_id}`}>
          <span className="font-medium">{ROLE_LABELS[r.role]}</span>
          {r.department_name && (
            <span className="text-muted-foreground">
              {" "}
              · {r.department_name}
            </span>
          )}
        </li>
      ))}
    </ul>
  );
}

function UserStatus({ user }: { user: UserRecord }) {
  return (
    <Badge variant={user.is_active ? "outline" : "destructive"}>
      {user.is_active ? "Active" : "Deactivated"}
    </Badge>
  );
}

/** Row actions live in one menu (Hick's law); (de)activation still goes through a confirmation. */
function UserActions({
  user,
  onEdit,
  onToggle,
}: {
  user: UserRecord;
  onEdit: (user: UserRecord) => void;
  onToggle: (user: UserRecord) => void;
}) {
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          variant="ghost"
          size="icon"
          className="shrink-0 mouse:size-9"
          aria-label={`Actions for ${user.full_name}`}
        >
          <MoreHorizontal aria-hidden />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end">
        <DropdownMenuItem onSelect={() => onEdit(user)}>
          <Pencil aria-hidden /> Edit
        </DropdownMenuItem>
        {user.is_active ? (
          <DropdownMenuItem
            className="text-destructive focus:text-destructive"
            onSelect={() => onToggle(user)}
          >
            <Ban aria-hidden /> Deactivate…
          </DropdownMenuItem>
        ) : (
          <DropdownMenuItem onSelect={() => onToggle(user)}>
            <RotateCcw aria-hidden /> Activate…
          </DropdownMenuItem>
        )}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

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
              <div className="hidden md:block">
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
                        <TableCell className="min-w-48">
                          <UserRoles user={u} />
                        </TableCell>
                        <TableCell>
                          <UserStatus user={u} />
                        </TableCell>
                        <TableCell className="w-12 text-right">
                          <UserActions
                            user={u}
                            onEdit={setEditing}
                            onToggle={setToggling}
                          />
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
              {/* Phones: stacked rows keep the actions in reach instead of a sideways-scrolling table. */}
              <ul className="divide-y md:hidden" aria-label="Users">
                {users.data.items.map((u) => (
                  <li key={u.id} className="flex items-start gap-3 py-3">
                    <div className="min-w-0 flex-1 space-y-1.5">
                      <div>
                        <p className="font-medium">{u.full_name}</p>
                        <p className="text-xs break-all text-muted-foreground">
                          {u.email}
                        </p>
                      </div>
                      <UserRoles user={u} />
                      <UserStatus user={u} />
                    </div>
                    <UserActions
                      user={u}
                      onEdit={setEditing}
                      onToggle={setToggling}
                    />
                  </li>
                ))}
              </ul>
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
