-- One row: when the data was taken, and whether it includes made-up issues.
select '{{ var("run_id") }}'::text as run_id, {{ snapshot_at() }} as data_as_of, {{ var("delay_days") }}::int as target_days,
    exists (
        select 1 from {{ ref('fct_issue_lifecycle') }} join {{ ref('dim_issue_flags') }} using (flags_key) where is_sample
    ) as includes_sample_data
