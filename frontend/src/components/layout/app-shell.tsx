"use client";

import { Bell, LogOut, Menu, UserCog } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";

import { ErrorState } from "@/components/shared/states";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  Sheet,
  SheetContent,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import { useLogout, useMe } from "@/features/auth/api";
import { IdleSessionGuard } from "@/features/auth/idle-session-guard";
import { useUnreadCount } from "@/features/notifications/api";
import { ApiError } from "@/lib/api-client";
import { ROLE_LABELS } from "@/lib/labels";
import { cn } from "@/lib/utils";
import type { Me } from "@/types/api";

import {
  APP_ICON as AppIcon,
  APP_NAME,
  navGroupsFor,
  pageLabelFor,
} from "./nav-items";
import { ShellLoading } from "./shell-loading";

function isActive(pathname: string, href: string): boolean {
  if (href === "/issues") return pathname === "/issues";
  return pathname === href || pathname.startsWith(`${href}/`);
}

function rolesSummary(me: Me): string {
  return [...new Set(me.roles.map((r) => ROLE_LABELS[r.role]))].join(", ");
}

function initials(name: string): string {
  return (
    name
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((part) => part[0]?.toUpperCase())
      .join("") || "?"
  );
}

function Avatar({ name, className }: { name: string; className?: string }) {
  return (
    <span
      aria-hidden
      className={cn(
        "flex size-8 shrink-0 items-center justify-center rounded-full bg-primary/10 text-xs font-semibold text-primary",
        className,
      )}
    >
      {initials(name)}
    </span>
  );
}

function SidebarNav({ me, onNavigate }: { me: Me; onNavigate?: () => void }) {
  const pathname = usePathname();
  return (
    <nav aria-label="Main" className="flex flex-1 flex-col gap-6 px-3 py-2">
      {navGroupsFor(me).map((group) => (
        <div key={group.label}>
          <p className="mb-2 px-3 text-[0.6875rem] font-semibold tracking-wider text-sidebar-foreground/75 uppercase">
            {group.label}
          </p>
          <ul className="flex flex-col gap-0.5">
            {group.items.map(({ href, label, icon: Icon }) => {
              const active = isActive(pathname, href);
              return (
                <li key={href}>
                  <Link
                    href={href}
                    onClick={onNavigate}
                    aria-current={active ? "page" : undefined}
                    className={cn(
                      "relative flex min-h-11 items-center gap-3 rounded-md px-3 py-2 text-sm font-medium text-sidebar-foreground/80 mouse:min-h-10 transition-colors duration-150 ease-standard hover:bg-sidebar-accent hover:text-sidebar-foreground focus-visible:ring-2 focus-visible:ring-white/70 focus-visible:outline-none",
                      active &&
                        "bg-sidebar-accent text-sidebar-foreground before:absolute before:inset-y-2 before:left-0 before:w-0.5 before:rounded-full before:bg-sidebar-primary",
                    )}
                  >
                    <Icon aria-hidden className="size-4 shrink-0" />
                    {label}
                  </Link>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </nav>
  );
}

/** Who is signed in and in what capacity, always visible on desktop (never truncated). */
function SidebarUser({ me }: { me: Me }) {
  return (
    <div className="m-3 flex items-center gap-3 rounded-lg border border-white/10 bg-white/5 p-3">
      <Avatar
        name={me.full_name}
        className="bg-white/15 text-sidebar-foreground"
      />
      <div className="min-w-0 text-sm">
        <p className="font-medium break-words text-sidebar-foreground">
          {me.full_name}
        </p>
        <p className="text-xs break-words text-sidebar-foreground/70">
          {rolesSummary(me)}
        </p>
      </div>
    </div>
  );
}

function Brand() {
  return (
    <Link
      href="/dashboard"
      className="flex items-center gap-2 rounded-md px-6 py-5 text-sidebar-foreground focus-visible:ring-2 focus-visible:ring-white/70 focus-visible:outline-none focus-visible:ring-inset"
    >
      <AppIcon aria-hidden className="size-6" />
      <span className="text-lg font-semibold">{APP_NAME}</span>
    </Link>
  );
}

function NotificationBell() {
  const { data } = useUnreadCount();
  const unread = data?.unread ?? 0;
  return (
    <Button variant="ghost" size="icon" asChild>
      <Link
        href="/notifications"
        aria-label={
          unread > 0 ? `Notifications, ${unread} unread` : "Notifications"
        }
        className="relative"
      >
        <Bell aria-hidden />
        {unread > 0 && (
          <span
            aria-hidden
            className="absolute top-1 right-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-destructive px-1 text-[10px] leading-none font-semibold text-white ring-2 ring-background"
          >
            {unread > 99 ? "99+" : unread}
          </span>
        )}
      </Link>
    </Button>
  );
}

function ProfileMenu({ me }: { me: Me }) {
  const logout = useLogout();
  const roles = rolesSummary(me);
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          variant="ghost"
          size="icon"
          className="rounded-full"
          aria-label={`Account: ${me.full_name}`}
        >
          <Avatar name={me.full_name} />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-64">
        <DropdownMenuLabel>
          <p className="break-words">{me.full_name}</p>
          <p className="truncate text-xs font-normal text-muted-foreground">
            {me.email}
          </p>
          <p className="mt-1 text-xs font-normal text-muted-foreground">
            {roles}
          </p>
        </DropdownMenuLabel>
        <DropdownMenuSeparator />
        <DropdownMenuItem asChild>
          <Link href="/account">
            <UserCog aria-hidden /> Account and security
          </Link>
        </DropdownMenuItem>
        <DropdownMenuItem
          disabled={logout.isPending}
          onSelect={() => logout.mutate()}
        >
          <LogOut aria-hidden /> Sign out
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { data: me, error, isPending, refetch } = useMe();
  const [mobileOpen, setMobileOpen] = useState(false);
  // A 401 is handled once, app-wide, by the query cache (providers.tsx): it signs out
  // and loads /login with ?next= pointing back here. Until then, show the loading shell.
  const unauthenticated = error instanceof ApiError && error.status === 401;

  if (isPending || unauthenticated) {
    return <ShellLoading />;
  }
  if (error || !me) {
    return (
      <div className="mx-auto max-w-lg p-8">
        <ErrorState error={error} onRetry={() => refetch()} />
      </div>
    );
  }

  return (
    <div className="flex min-h-dvh">
      <a
        href="#main"
        className="sr-only z-50 rounded bg-background px-3 py-2 focus:not-sr-only focus:absolute focus:top-2 focus:left-2"
      >
        Skip to content
      </a>
      <IdleSessionGuard />
      <aside className="sticky top-0 hidden h-dvh w-64 shrink-0 flex-col bg-sidebar lg:flex print:hidden">
        <Brand />
        <div className="flex flex-1 flex-col overflow-y-auto">
          <SidebarNav me={me} />
        </div>
        <SidebarUser me={me} />
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center gap-1 border-b bg-background/95 px-2 backdrop-blur sm:gap-2 sm:px-4 print:hidden">
          <Sheet open={mobileOpen} onOpenChange={setMobileOpen}>
            <SheetTrigger asChild>
              <Button
                variant="ghost"
                size="icon"
                className="lg:hidden"
                aria-label="Open navigation"
              >
                <Menu aria-hidden />
              </Button>
            </SheetTrigger>
            <SheetContent className="flex flex-col bg-sidebar pb-[env(safe-area-inset-bottom)] pl-[env(safe-area-inset-left)] text-sidebar-foreground">
              <SheetTitle className="sr-only">Navigation</SheetTitle>
              <Brand />
              <div className="flex flex-1 flex-col overflow-y-auto">
                <SidebarNav me={me} onNavigate={() => setMobileOpen(false)} />
              </div>
              <SidebarUser me={me} />
            </SheetContent>
          </Sheet>
          <p className="min-w-0 flex-1 truncate text-sm font-semibold lg:hidden">
            {pageLabelFor(me, pathname) ?? APP_NAME}
          </p>
          <div className="hidden flex-1 lg:block" />
          <NotificationBell />
          <ProfileMenu me={me} />
        </header>
        <main
          id="main"
          className="mx-auto w-full max-w-7xl flex-1 p-4 sm:p-6 lg:p-8"
        >
          {children}
        </main>
      </div>
    </div>
  );
}
