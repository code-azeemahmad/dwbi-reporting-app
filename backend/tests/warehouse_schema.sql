-- Copy of the published warehouse structure (schemas `mart` and `audit`, no data), so the
-- analytics API is tested against the real tables, grants and row-level security.
-- Generated from a real run; after changing analytics/dbt/models/mart, regenerate with:
--   pg_dump -d warehouse --schema-only --no-owner -n mart -n audit
-- and rename warehouse_reader to warehouse_test_reader.
CREATE SCHEMA audit;
CREATE SCHEMA mart;
CREATE TABLE audit.pipeline_run (
    run_id text NOT NULL,
    started_at timestamp with time zone NOT NULL,
    finished_at timestamp with time zone,
    status text NOT NULL,
    error text,
    CONSTRAINT pipeline_run_status_check CHECK ((status = ANY (ARRAY['running'::text, 'succeeded'::text, 'failed'::text])))
);
CREATE TABLE audit.run_step (
    run_id text NOT NULL,
    "position" integer NOT NULL,
    layer text NOT NULL,
    name text NOT NULL,
    rows bigint,
    quarantined bigint DEFAULT 0 NOT NULL,
    seconds numeric(10,2)
);
CREATE TABLE audit.test_result (
    run_id text NOT NULL,
    name text NOT NULL,
    status text NOT NULL,
    failures bigint
);
CREATE TABLE mart.dim_category (
    category_key integer,
    category_id text,
    category_name text,
    is_financial boolean,
    is_active boolean
);
CREATE TABLE mart.dim_date (
    date_key integer,
    full_date date,
    year integer,
    quarter integer,
    month integer,
    month_name text,
    year_month text,
    iso_week integer,
    day_of_week integer,
    day_name text,
    is_weekend boolean,
    season text,
    academic_term text
);
CREATE TABLE mart.dim_department (
    department_key integer,
    department_id text,
    department_code text,
    department_name text,
    is_active boolean,
    valid_from timestamp with time zone,
    valid_to timestamp with time zone,
    is_current boolean,
    version integer
);
CREATE TABLE mart.dim_issue_flags (
    flags_key integer,
    is_financial boolean,
    was_reopened boolean,
    has_photo_or_video boolean,
    is_duplicate boolean,
    is_sample boolean
);
CREATE TABLE mart.dim_priority (
    priority_key integer,
    priority text,
    priority_name text
);
CREATE TABLE mart.dim_reporter (
    reporter_key integer,
    reporter_pseudonym text,
    reporter_role text,
    is_sample boolean
);
CREATE TABLE mart.dim_room (
    room_key integer,
    room_id text,
    department_id text,
    building text,
    floor text,
    floor_number integer,
    room_number text,
    room_name text,
    room_label text,
    room_type text,
    capacity integer,
    area_sqft integer,
    capacity_band text,
    is_active boolean,
    valid_from timestamp with time zone,
    valid_to timestamp with time zone,
    is_current boolean,
    version integer
);
CREATE TABLE mart.dim_status (
    status_key integer,
    status text,
    status_name text,
    status_group text,
    is_open boolean
);
CREATE TABLE mart.dim_vendor (
    vendor_key integer,
    vendor_name text
);
CREATE TABLE mart.fct_issue_lifecycle (
    issue_number text,
    issue_id text,
    department_id text,
    department_key integer,
    room_key integer,
    category_key integer,
    priority_key integer,
    status_key integer,
    reporter_key integer,
    flags_key integer,
    reported_date_key integer,
    reviewed_date_key integer,
    approved_date_key integer,
    work_started_date_key integer,
    resolved_date_key integer,
    closed_date_key integer,
    issue_count integer,
    open_count integer,
    delayed_count integer,
    resolved_count integer,
    on_time_count integer,
    rejected_count integer,
    reopen_count integer,
    resolution_days numeric,
    hours_waiting numeric,
    hours_review numeric,
    hours_approved numeric,
    hours_repair numeric,
    hours_closing numeric,
    estimated_cost numeric(12,2),
    requested_budget numeric(12,2),
    reported_at timestamp with time zone
);
CREATE TABLE mart.fct_open_issue_daily (
    date_key integer,
    issue_number text,
    department_id text,
    department_key integer,
    room_key integer,
    category_key integer,
    priority_key integer,
    status_key integer,
    open_count integer,
    delayed_count integer,
    age_days numeric
);
CREATE TABLE mart.fct_status_transition (
    event_id text,
    issue_number text,
    department_id text,
    department_key integer,
    room_key integer,
    category_key integer,
    priority_key integer,
    date_key integer,
    from_status_key integer,
    to_status_key integer,
    transition_count integer,
    reopen_count integer,
    hours_in_previous_status numeric
);
CREATE TABLE mart.fct_work_order (
    work_order_no text,
    issue_number text,
    department_id text,
    department_key integer,
    room_key integer,
    category_key integer,
    vendor_key integer,
    started_date_key integer,
    completed_date_key integer,
    work_order_count integer,
    labour_cost numeric(12,2),
    material_cost numeric(12,2),
    total_cost numeric,
    days_taken integer
);
CREATE TABLE mart.meta_refresh (
    run_id text,
    data_as_of timestamp with time zone,
    target_days integer,
    includes_sample_data boolean
);
ALTER TABLE ONLY audit.pipeline_run
    ADD CONSTRAINT pipeline_run_pkey PRIMARY KEY (run_id);
ALTER TABLE ONLY audit.run_step
    ADD CONSTRAINT run_step_pkey PRIMARY KEY (run_id, "position");
ALTER TABLE ONLY audit.test_result
    ADD CONSTRAINT test_result_pkey PRIMARY KEY (run_id, name);
CREATE INDEX "26acb6ab522b0201361c0a61b24f13db" ON mart.fct_work_order USING btree (department_id, started_date_key);
CREATE UNIQUE INDEX "37563aa4a50b273bda578d0e996d08e8" ON mart.dim_department USING btree (department_key);
CREATE UNIQUE INDEX "7c6594008913f61aed9318c5b6ed7422" ON mart.fct_issue_lifecycle USING btree (issue_number);
CREATE UNIQUE INDEX a5aa48903f1561923ea7a55a22d59be1 ON mart.dim_room USING btree (room_key);
CREATE INDEX ad3a2611e0460b7069bd6b468afbedd7 ON mart.dim_room USING btree (department_id);
CREATE INDEX bbe1ef42513ffee1e7b00349f305773b ON mart.fct_status_transition USING btree (department_id, date_key);
CREATE INDEX d288b718c84c82e186d42624d965fa6b ON mart.fct_open_issue_daily USING btree (date_key, department_id);
CREATE INDEX f4af1238ae5618e4e0e97caf7ae4b756 ON mart.fct_issue_lifecycle USING btree (department_id, reported_date_key);
CREATE UNIQUE INDEX fb04eb72f68dd7d14e4a73ede577cba6 ON mart.dim_date USING btree (date_key);
ALTER TABLE ONLY audit.run_step
    ADD CONSTRAINT run_step_run_id_fkey FOREIGN KEY (run_id) REFERENCES audit.pipeline_run(run_id) ON DELETE CASCADE;
ALTER TABLE ONLY audit.test_result
    ADD CONSTRAINT test_result_run_id_fkey FOREIGN KEY (run_id) REFERENCES audit.pipeline_run(run_id) ON DELETE CASCADE;
CREATE POLICY department_scope ON mart.dim_department FOR SELECT TO warehouse_test_reader USING (((current_setting('app.scope'::text, true) = 'university'::text) OR ((current_setting('app.scope'::text, true) = 'department'::text) AND ((department_id = current_setting('app.department_id'::text, true)) OR (department_id IS NULL)))));
CREATE POLICY department_scope ON mart.dim_room FOR SELECT TO warehouse_test_reader USING (((current_setting('app.scope'::text, true) = 'university'::text) OR ((current_setting('app.scope'::text, true) = 'department'::text) AND ((department_id = current_setting('app.department_id'::text, true)) OR (department_id IS NULL)))));
CREATE POLICY department_scope ON mart.fct_issue_lifecycle FOR SELECT TO warehouse_test_reader USING (((current_setting('app.scope'::text, true) = 'university'::text) OR ((current_setting('app.scope'::text, true) = 'department'::text) AND ((department_id = current_setting('app.department_id'::text, true)) OR (department_id IS NULL)))));
CREATE POLICY department_scope ON mart.fct_open_issue_daily FOR SELECT TO warehouse_test_reader USING (((current_setting('app.scope'::text, true) = 'university'::text) OR ((current_setting('app.scope'::text, true) = 'department'::text) AND ((department_id = current_setting('app.department_id'::text, true)) OR (department_id IS NULL)))));
CREATE POLICY department_scope ON mart.fct_status_transition FOR SELECT TO warehouse_test_reader USING (((current_setting('app.scope'::text, true) = 'university'::text) OR ((current_setting('app.scope'::text, true) = 'department'::text) AND ((department_id = current_setting('app.department_id'::text, true)) OR (department_id IS NULL)))));
CREATE POLICY department_scope ON mart.fct_work_order FOR SELECT TO warehouse_test_reader USING (((current_setting('app.scope'::text, true) = 'university'::text) OR ((current_setting('app.scope'::text, true) = 'department'::text) AND ((department_id = current_setting('app.department_id'::text, true)) OR (department_id IS NULL)))));
ALTER TABLE mart.dim_department ENABLE ROW LEVEL SECURITY;
ALTER TABLE mart.dim_room ENABLE ROW LEVEL SECURITY;
ALTER TABLE mart.fct_issue_lifecycle ENABLE ROW LEVEL SECURITY;
ALTER TABLE mart.fct_open_issue_daily ENABLE ROW LEVEL SECURITY;
ALTER TABLE mart.fct_status_transition ENABLE ROW LEVEL SECURITY;
ALTER TABLE mart.fct_work_order ENABLE ROW LEVEL SECURITY;
GRANT USAGE ON SCHEMA audit TO warehouse_test_reader;
GRANT USAGE ON SCHEMA mart TO warehouse_test_reader;
GRANT SELECT ON TABLE audit.pipeline_run TO warehouse_test_reader;
GRANT SELECT ON TABLE audit.run_step TO warehouse_test_reader;
GRANT SELECT ON TABLE audit.test_result TO warehouse_test_reader;
GRANT SELECT ON TABLE mart.dim_category TO warehouse_test_reader;
GRANT SELECT ON TABLE mart.dim_date TO warehouse_test_reader;
GRANT SELECT ON TABLE mart.dim_department TO warehouse_test_reader;
GRANT SELECT ON TABLE mart.dim_issue_flags TO warehouse_test_reader;
GRANT SELECT ON TABLE mart.dim_priority TO warehouse_test_reader;
GRANT SELECT ON TABLE mart.dim_reporter TO warehouse_test_reader;
GRANT SELECT ON TABLE mart.dim_room TO warehouse_test_reader;
GRANT SELECT ON TABLE mart.dim_status TO warehouse_test_reader;
GRANT SELECT ON TABLE mart.dim_vendor TO warehouse_test_reader;
GRANT SELECT ON TABLE mart.fct_issue_lifecycle TO warehouse_test_reader;
GRANT SELECT ON TABLE mart.fct_open_issue_daily TO warehouse_test_reader;
GRANT SELECT ON TABLE mart.fct_status_transition TO warehouse_test_reader;
GRANT SELECT ON TABLE mart.fct_work_order TO warehouse_test_reader;
GRANT SELECT ON TABLE mart.meta_refresh TO warehouse_test_reader;
