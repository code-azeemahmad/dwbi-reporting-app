import type { AnswerPart } from "@/types/assistant";

/** The address that shows the same figure in the explorer. */
export function explorerLink(query: NonNullable<AnswerPart["query"]>): string {
  const { measure, rows, columns, filters } = query;
  const params = new URLSearchParams({ tab: "explorer", measure, rows });
  for (const [key, value] of Object.entries({ columns, ...filters }))
    if (value) params.set(key, value);
  return `/analytics?${params.toString()}`;
}
