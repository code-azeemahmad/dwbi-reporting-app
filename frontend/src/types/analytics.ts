/** Responses of /api/v1/analytics (backend: app/schemas/analytics.py). */

export type Unit = "count" | "days" | "percent" | "currency" | "ratio";
export type Values = Record<string, number | null>;

export interface ReportMeta {
  data_as_of: string;
  data_date: string;
  target_days: number;
  includes_sample_data: boolean;
  scope: "department" | "university";
  department_id: string | null;
  department_name: string | null;
}

export interface MeasureInfo {
  name: string;
  label: string;
  unit: Unit;
  description: string;
}

export interface Totals {
  measures: MeasureInfo[];
  values: Values;
}

export interface Member {
  key: string | null;
  label: string;
}

export interface TableRow extends Member {
  values: Values;
}

export interface ReportTable {
  dimension: string;
  measures: MeasureInfo[];
  rows: TableRow[];
}

export interface ReportMatrix {
  row_dimension: string;
  column_dimension: string;
  measure: MeasureInfo;
  columns: Member[];
  rows: (Member & { values: (number | null)[] })[];
}

export interface AnalyticsReport {
  meta: ReportMeta;
  totals: Totals;
  /** Tables the caller may not see are absent. */
  tables: Record<string, ReportTable | undefined>;
  matrices: Record<string, ReportMatrix | undefined>;
}

export interface FilterChoices {
  departments: Member[];
  buildings: string[];
  categories: Member[];
  first_date: string | null;
  last_date: string;
}

export interface PipelineRun {
  run_id: string;
  started_at: string;
  finished_at: string | null;
  status: "running" | "succeeded" | "failed";
  error: string | null;
}

export interface PipelineStatus {
  runs: PipelineRun[];
  steps: {
    layer: string;
    name: string;
    rows: number | null;
    quarantined: number;
    seconds: number | null;
  }[];
  tests_passed: number;
  tests_failed: number;
  failed_tests: string[];
}
