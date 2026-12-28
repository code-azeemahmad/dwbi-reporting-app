"use client";

import { Tabs as TabsPrimitive } from "radix-ui";
import * as React from "react";

import { cn } from "@/lib/utils";

import { ScrollArea } from "./scroll-area";

const Tabs = TabsPrimitive.Root;

/** Scrolls the open tab to the middle of a row of tabs that is wider than the screen. */
function useOpenTabInView(ref: React.RefObject<HTMLDivElement | null>) {
  React.useEffect(() => {
    const row = ref.current;
    if (!row) return;
    const showOpenTab = () => {
      const open = row.querySelector('[role="tab"][data-state="active"]');
      if (!open) return;
      const box = row.getBoundingClientRect();
      const tab = open.getBoundingClientRect();
      row.scrollLeft += tab.left - box.left - (box.width - tab.width) / 2;
    };
    showOpenTab();
    // Only when another tab opens, so the row never moves under a swiping finger.
    const observer = new MutationObserver(showOpenTab);
    observer.observe(row, { subtree: true, attributeFilter: ["data-state"] });
    return () => observer.disconnect();
  }, [ref]);
}

/** One row that scrolls sideways under a finger; with a mouse it wraps onto more rows. */
function TabsList({
  className,
  ...props
}: React.ComponentProps<typeof TabsPrimitive.List>) {
  const row = React.useRef<HTMLDivElement>(null);
  useOpenTabInView(row);
  return (
    <ScrollArea
      ref={row}
      className="[scrollbar-width:none]"
      wrapperClassName={cn(
        "w-fit max-w-full overflow-hidden rounded-lg bg-muted text-muted-foreground",
        className,
      )}
    >
      <TabsPrimitive.List
        className="flex w-max min-w-full items-center gap-[3px] p-[3px] mouse:w-auto mouse:flex-wrap"
        {...props}
      />
    </ScrollArea>
  );
}

function TabsTrigger({
  className,
  ...props
}: React.ComponentProps<typeof TabsPrimitive.Trigger>) {
  return (
    <TabsPrimitive.Trigger
      className={cn(
        "inline-flex h-10 items-center justify-center gap-1.5 rounded-md px-3 text-sm mouse:h-[1.875rem] font-medium whitespace-nowrap transition-[color,box-shadow] focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:outline-none disabled:pointer-events-none disabled:opacity-50 data-[state=active]:bg-background data-[state=active]:text-foreground data-[state=active]:shadow-sm",
        className,
      )}
      {...props}
    />
  );
}

function TabsContent({
  className,
  ...props
}: React.ComponentProps<typeof TabsPrimitive.Content>) {
  return (
    <TabsPrimitive.Content
      className={cn("flex-1 outline-none", className)}
      {...props}
    />
  );
}

export { Tabs, TabsContent, TabsList, TabsTrigger };
