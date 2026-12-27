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

export interface DimensionInfo {
  name: string;
  label: string;
  is_time: boolean;
  /** The next level of detail, e.g. month after year. */
  drill_to: string | null;
}

export interface ExplorerMeasure extends MeasureInfo {
  dimensions: string[];
  /** One of these must be among the rows and columns. */
  needs: string[];
}

export interface ExplorerModel {
  measures: ExplorerMeasure[];
  dimensions: DimensionInfo[];
}

export interface ExploreMember extends Member {
  total: number | null;
}

export interface ExploreResult {
  meta: ReportMeta;
  measure: MeasureInfo;
  row_dimension: DimensionInfo;
  column_dimension: DimensionInfo | null;
  columns: ExploreMember[];
  rows: (ExploreMember & { values: (number | null)[] })[];
  total: number | null;
  row_count: number;
  column_count: number;
  room_label: string | null;
  /** Only for administrators. */
  sql: string[] | null;
}

export interface MonthlyFigure {
  measure: MeasureInfo;
  value: number | null;
  previous: number | null;
}

export interface MonthlyReport {
  meta: ReportMeta;
  month: string;
  previous_month: string | null;
  is_complete: boolean;
  months: string[];
  figures: MonthlyFigure[];
  tables: Record<string, ReportTable | undefined>;
}
