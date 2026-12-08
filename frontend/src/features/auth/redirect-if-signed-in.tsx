"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useEffect } from "react";

import { useMe } from "./api";
import { safeNext } from "./login-form";

/** Sign-in pages are for signed-out visitors: send a signed-in user on into the app. */
export function RedirectIfSignedIn() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { data: me } = useMe();
  const next = searchParams.get("next");

  useEffect(() => {
    if (me) router.replace(safeNext(next));
  }, [me, next, router]);

  return null;
}
