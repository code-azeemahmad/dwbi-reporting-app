{{ config(indexes=[{'columns': ['date_key', 'department_id']}]) }}
-- Periodic snapshot: every issue that was still open at the end of each day. Counts add up
-- across rooms and problems but not across days (semi-additive).
with open_periods as (
    select b.*, s.status_key from {{ ref('bv_status_interval') }} b
    join {{ ref('dim_status') }} s on s.status = b.status
    where s.is_open
), days as (
    select o.*, day::date as day,
        least((day::date + 1)::timestamp at time zone '{{ var("campus_timezone") }}', {{ snapshot_at() }}) as end_of_day
    from open_periods o
    cross join lateral generate_series(
        {{ campus_date('o.started_at') }}, {{ campus_date('coalesce(o.finished_at, ' ~ snapshot_at() ~ ')') }}, interval '1 day'
    ) as day
)
select
    {{ date_key('day') }} as date_key, l.issue_number, l.department_id,
    l.department_key, l.room_key, l.category_key, l.priority_key, d.status_key,
    1 as open_count,
    (l.reported_at < end_of_day - interval '{{ var("delay_days") }} days')::int as delayed_count,
    round(({{ hours_between('l.reported_at', 'end_of_day') }} / 24)::numeric, 3) as age_days
from days d
join {{ ref('hub_issue') }} h using (issue_hk)
join {{ ref('fct_issue_lifecycle') }} l using (issue_number)
where d.started_at <= end_of_day and (d.finished_at is null or d.finished_at > end_of_day)
