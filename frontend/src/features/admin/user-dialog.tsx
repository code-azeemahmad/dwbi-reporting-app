"use client";

import { Loader2, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Combobox } from "@/components/ui/combobox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/native-select";
import { useDepartments } from "@/features/organization/api";
import { useSaveUser, type RoleGrantInput } from "@/features/users/api";
import { errorMessage } from "@/lib/api-client";
import { ROLE_LABELS } from "@/lib/labels";
import { SYSTEM_WIDE_ROLES } from "@/lib/roles";
import { cn } from "@/lib/utils";
import type { RoleName, UserRecord } from "@/types/api";

const ROLES = Object.keys(ROLE_LABELS) as RoleName[];
const MIN_PASSWORD = 10;
const needsDepartment = (role: RoleName) => !SYSTEM_WIDE_ROLES.includes(role);

export function UserDialog({
  user,
  open,
  onOpenChange,
}: {
  user: UserRecord | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const departments = useDepartments(true);
  const save = useSaveUser();
  const [fullName, setFullName] = useState(user?.full_name ?? "");
  const [email, setEmail] = useState(user?.email ?? "");
  const [password, setPassword] = useState("");
  const [roles, setRoles] = useState<RoleGrantInput[]>(
    user?.roles.map((r) => ({
      role: r.role,
      department_id: r.department_id,
    })) ?? [{ role: "teacher", department_id: null }],
  );

  const problems: string[] = [];
  if (!fullName.trim()) problems.push("Name is required");
  if (!/^\S+@\S+\.\S+$/.test(email)) problems.push("A valid email is required");
  if (!user && password.length < MIN_PASSWORD)
    problems.push(`Password must be at least ${MIN_PASSWORD} characters`);
  if (user && password && password.length < MIN_PASSWORD)
    problems.push(`Password must be at least ${MIN_PASSWORD} characters`);
  if (roles.length === 0) problems.push("Add at least one role");
  if (roles.some((r) => needsDepartment(r.role) && !r.department_id))
    problems.push("Departmental roles need a department");
  const departmentIds = roles
    .filter((r) => needsDepartment(r.role))
    .flatMap((r) => r.department_id ?? []);
  if (new Set(departmentIds).size > 1)
    problems.push("A user belongs to one department");

  const setRole = (i: number, patch: Partial<RoleGrantInput>) =>
    setRoles((prev) => prev.map((r, j) => (j === i ? { ...r, ...patch } : r)));

  const submit = () => {
    if (problems.length) return;
    save.mutate(
      {
        id: user?.id,
        body: {
          full_name: fullName.trim(),
          email: email.trim(),
          ...(password ? { password } : {}),
          roles: roles.map((r) => ({
            role: r.role,
            department_id: needsDepartment(r.role) ? r.department_id : null,
          })),
        },
      },
      {
        onSuccess: () => {
          toast.success(user ? "User updated" : "User created");
          onOpenChange(false);
        },
      },
    );
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-xl">
        <DialogHeader>
          <DialogTitle>{user ? "Edit user" : "New user"}</DialogTitle>
        </DialogHeader>
        <div className="space-y-3">
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor="u-name">Full name</Label>
              <Input
                id="u-name"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="u-email">Email</Label>
              <Input
                id="u-email"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </div>
          </div>
          <div className="space-y-2">
            <Label htmlFor="u-password">
              {user ? "New password (leave blank to keep)" : "Initial password"}
            </Label>
            <Input
              id="u-password"
              type="password"
              autoComplete="new-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </div>
          <fieldset className="space-y-2">
            <legend className="text-sm font-medium">Roles</legend>
            {roles.map((r, i) => (
              <div
                key={i}
                // Phones: the department goes below the role, where its name fits.
                className={cn(
                  "flex gap-2",
                  needsDepartment(r.role) &&
                    "max-sm:flex-wrap max-sm:*:first:basis-full",
                )}
              >
                <NativeSelect
                  aria-label={`Role ${i + 1}`}
                  value={r.role}
                  onChange={(e) =>
                    setRole(i, { role: e.target.value as RoleName })
                  }
                >
                  {ROLES.map((role) => (
                    <option key={role} value={role}>
                      {ROLE_LABELS[role]}
                    </option>
                  ))}
                </NativeSelect>
                {needsDepartment(r.role) && (
                  <Combobox
                    aria-label={`Department for role ${i + 1}`}
                    value={r.department_id ?? ""}
                    onChange={(id) => setRole(i, { department_id: id })}
                    options={
                      departments.data?.map((d) => ({
                        value: d.id,
                        label: d.name,
                      })) ?? []
                    }
                    placeholder="Select department"
                    searchPlaceholder="Search departments"
                    emptyText="No department found"
                    className="min-w-0 max-sm:w-auto max-sm:flex-1"
                  />
                )}
                <Button
                  variant="ghost"
                  size="icon"
                  aria-label={`Remove role ${i + 1}`}
                  onClick={() =>
                    setRoles((prev) => prev.filter((_, j) => j !== i))
                  }
                >
                  <Trash2 aria-hidden />
                </Button>
              </div>
            ))}
            <Button
              variant="outline"
              size="sm"
              onClick={() =>
                setRoles((prev) => [
                  ...prev,
                  {
                    role: "teacher",
                    department_id:
                      prev.find((r) => r.department_id)?.department_id ?? null,
                  },
                ])
              }
            >
              <Plus aria-hidden /> Add role
            </Button>
          </fieldset>
          {problems.length > 0 && (
            <p className="text-sm text-muted-foreground">{problems[0]}</p>
          )}
          {save.isError && (
            <p role="alert" className="text-sm text-destructive">
              {errorMessage(save.error)}
            </p>
          )}
        </div>
        <DialogFooter>
          <Button
            variant="outline"
            onClick={() => onOpenChange(false)}
            disabled={save.isPending}
          >
            Cancel
          </Button>
          <Button
            onClick={submit}
            disabled={problems.length > 0 || save.isPending}
          >
            {save.isPending && <Loader2 className="animate-spin" aria-hidden />}
            {user ? "Save" : "Create user"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
