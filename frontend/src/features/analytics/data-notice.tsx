import { Database, FlaskConical } from "lucide-react";

import { formatDateTime } from "@/lib/labels";
import type { ReportMeta } from "@/types/analytics";

/** What the figures are about. A department unknown to the warehouse has no name there. */
function subject({ scope, department_name }: ReportMeta): string {
  if (department_name) return department_name;
  return scope === "university"
    ? "Whole university"
    : "This department (no data yet)";
}

/** How fresh the figures are, and whether any of them are made up. */
export function DataNotice({ meta }: { meta: ReportMeta }) {
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-sm text-muted-foreground">
      <p className="font-medium text-foreground">{subject(meta)}</p>
      <p className="flex items-center gap-1.5">
        <Database aria-hidden className="size-4 shrink-0" />
        <span>
          Data as of{" "}
          <time dateTime={meta.data_as_of}>
            {formatDateTime(meta.data_as_of)}
          </time>
        </span>
      </p>
      {meta.includes_sample_data && (
        <p className="flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 tone-warning">
          <FlaskConical aria-hidden className="size-3.5 shrink-0" />
          Includes sample data
        </p>
      )}
    </div>
  );
}
