/**
 * Full-page navigation. Unlike router.replace, it discards every bit of client state:
 * the React tree, routes Next.js keeps hidden with <Activity>, form values and the
 * TanStack Query cache. `replace` keeps the page being left out of the history.
 */
export function hardNavigate(url: string): void {
  window.location.replace(url);
}

export function reloadPage(): void {
  window.location.reload();
}

export function currentPath(): string {
  return `${window.location.pathname}${window.location.search}`;
}
