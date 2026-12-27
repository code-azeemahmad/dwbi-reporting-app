-- Two facts must agree: today's row of the daily snapshot and the open issues.
select * from (
    select
        (select coalesce(sum(open_count), 0) from {{ ref('fct_issue_lifecycle') }}) as open_now,
        (select coalesce(sum(delayed_count), 0) from {{ ref('fct_issue_lifecycle') }}) as delayed_now,
        (select coalesce(sum(open_count), 0) from {{ ref('fct_open_issue_daily') }}
         where date_key = {{ date_key(campus_date(snapshot_at())) }}) as open_today,
        (select coalesce(sum(delayed_count), 0) from {{ ref('fct_open_issue_daily') }}
         where date_key = {{ date_key(campus_date(snapshot_at())) }}) as delayed_today
) t where open_now <> open_today or delayed_now <> delayed_today
