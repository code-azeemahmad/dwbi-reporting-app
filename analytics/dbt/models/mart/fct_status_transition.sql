{{ config(indexes=[{'columns': ['department_id', 'date_key']}]) }}
-- Transaction fact: one row each time an issue changes status.
select
    b.event_id, l.issue_number, l.department_id, l.department_key, l.room_key, l.category_key, l.priority_key,
    {{ date_key(campus_date('b.started_at')) }} as date_key,
    coalesce(f.status_key, -1) as from_status_key, t.status_key as to_status_key,
    1 as transition_count,
    coalesce(b.old_status in ('resolved', 'closed') and b.status = 'under_review', false)::int as reopen_count,
    round({{ hours_between('lag(b.started_at) over (partition by b.issue_hk order by b.started_at, b.event_id)', 'b.started_at') }}::numeric, 3)
        as hours_in_previous_status
from {{ ref('bv_status_interval') }} b
join {{ ref('hub_issue') }} h using (issue_hk)
join {{ ref('fct_issue_lifecycle') }} l using (issue_number)
left join {{ ref('dim_status') }} f on f.status = b.old_status
join {{ ref('dim_status') }} t on t.status = b.status
