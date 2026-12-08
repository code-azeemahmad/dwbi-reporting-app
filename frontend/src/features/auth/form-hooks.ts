"use client";

import { useId, useLayoutEffect, useRef } from "react";

/**
 * Element ids unique to this form instance. Next.js keeps recently visited pages in the
 * document (hidden), so fixed ids such as "email" would clash between the sign-in,
 * sign-up and password pages and point labels at the wrong field.
 */
export function useFieldIds(): (name: string) => string {
  const base = useId();
  return (name) => `${base}-${name}`;
}

/**
 * Run `reset` when the page is hidden (Next.js keeps it alive after navigating away) or
 * unmounted, so typed passwords, codes and old error messages are gone on return.
 */
export function useResetOnHide(reset: () => void): void {
  const latest = useRef(reset);
  useLayoutEffect(() => {
    latest.current = reset;
  });
  useLayoutEffect(() => () => latest.current(), []);
}
