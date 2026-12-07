export interface DayGroup<T> {
  label: "Today" | "Earlier";
  items: T[];
}

function sameLocalDay(a: Date, b: Date): boolean {
  return (
    a.getFullYear() === b.getFullYear() &&
    a.getMonth() === b.getMonth() &&
    a.getDate() === b.getDate()
  );
}

/**
 * Splits a newest-first list into "Today" and "Earlier" (in the viewer's time zone),
 * keeping order and dropping empty groups, so recent activity is found at a glance.
 */
export function groupByDay<T extends { created_at: string }>(
  items: T[],
  now: Date = new Date(),
): DayGroup<T>[] {
  const today = items.filter((i) => sameLocalDay(new Date(i.created_at), now));
  const earlier = items.filter(
    (i) => !sameLocalDay(new Date(i.created_at), now),
  );
  const groups: DayGroup<T>[] = [
    { label: "Today", items: today },
    { label: "Earlier", items: earlier },
  ];
  return groups.filter((g) => g.items.length > 0);
}
