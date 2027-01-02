{{ config(indexes=[{'columns': ['issue_number'], 'unique': true}, {'columns': ['department_id', 'reported_date_key']}]) }}
-- Accumulating snapshot: one row per issue, filled in as it moves through the workflow.
with last_review as (
    select issue_hk, max(started_at) as reviewed_at
    from {{ ref('bv_status_interval') }} where status = 'under_review' group by issue_hk
), stages as (
    -- Reopened issues pass a stage twice: time adds up, dates come from the latest pass.
    -- An officer can hand an issue back, so 'approved' can also repeat within one pass: the first counts.
    select b.issue_hk,
        max(r.reviewed_at) as reviewed_at,
        min(b.started_at) filter (where status = 'approved' and started_at >= r.reviewed_at) as approved_at,
        max(b.started_at) filter (where status = 'in_progress' and started_at >= r.reviewed_at) as work_started_at,
        count(*) filter (where status = 'under_review' and old_status in ('resolved', 'closed')) as reopen_count,
        {% for statuses, name in [("'submitted'", 'waiting'), ("'under_review'", 'review'), ("'approved', 'assigned'", 'approved'),
                                ("'in_progress'", 'repair'), ("'resolved'", 'closing')] %}
        sum({{ hours_between('started_at', 'finished_at') }}) filter (where status in ({{ statuses }}) and finished_at is not null)
            as hours_{{ name }}{% if not loop.last %},{% endif %}
        {% endfor %}
    from {{ ref('bv_status_interval') }} b left join last_review r using (issue_hk)
    group by b.issue_hk
)
select
    i.issue_number, i.issue_id, h.department_id,
    d.department_key, coalesce(r.room_key, -1) as room_key, c.category_key, p.priority_key,
    s.status_key, rep.reporter_key, f.flags_key,
    {{ date_key(campus_date('i.created_at')) }} as reported_date_key,
    {{ date_key(campus_date('g.reviewed_at')) }} as reviewed_date_key,
    {{ date_key(campus_date('g.approved_at')) }} as approved_date_key,
    {{ date_key(campus_date('g.work_started_at')) }} as work_started_date_key,
    {{ date_key(campus_date('i.resolved_at')) }} as resolved_date_key,
    {{ date_key(campus_date('i.closed_at')) }} as closed_date_key,
    1 as issue_count,
    s.is_open::int as open_count,
    (s.is_open and i.created_at < {{ snapshot_at() }} - interval '{{ var("delay_days") }} days')::int as delayed_count,
    (i.resolved_at is not null)::int as resolved_count,
    (i.resolved_at is not null and i.resolved_at - i.created_at <= interval '{{ var("delay_days") }} days')::int as on_time_count,
    (i.status = 'rejected')::int as rejected_count,
    g.reopen_count::int,
    round(({{ hours_between('i.created_at', 'i.resolved_at') }} / 24)::numeric, 4) as resolution_days,
    round(g.hours_waiting::numeric, 3) as hours_waiting,
    round(g.hours_review::numeric, 3) as hours_review,
    round(g.hours_approved::numeric, 3) as hours_approved,
    round(g.hours_repair::numeric, 3) as hours_repair,
    round(g.hours_closing::numeric, 3) as hours_closing,
    i.estimated_cost, i.requested_budget,
    i.created_at as reported_at
from {{ ref('bv_issue_current') }} i
join stages g using (issue_hk)
join {{ ref('hub_department') }} h using (department_hk)
join {{ ref('dim_department') }} d
    on d.department_id = h.department_id and i.created_at >= d.valid_from and i.created_at < d.valid_to
left join {{ ref('hub_room') }} hr on hr.room_hk = i.room_hk
left join {{ ref('dim_room') }} r
    on r.room_id = hr.room_id and i.created_at >= r.valid_from and i.created_at < r.valid_to
join {{ ref('hub_category') }} hc on hc.category_hk = i.category_hk
join {{ ref('dim_category') }} c on c.category_id = hc.category_id
join {{ ref('dim_priority') }} p on p.priority = i.priority
join {{ ref('dim_status') }} s on s.status = i.status
join {{ ref('hub_person') }} hp on hp.person_hk = i.person_hk
join {{ ref('dim_reporter') }} rep on rep.reporter_pseudonym = hp.person
join {{ ref('dim_issue_flags') }} f
    on f.is_financial = c.is_financial and f.was_reopened = (g.reopen_count > 0)
    and f.has_photo_or_video = i.has_media and f.is_duplicate = (i.status = 'duplicate')
    and f.is_sample = rep.is_sample
