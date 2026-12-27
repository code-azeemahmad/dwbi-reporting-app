{{ config(indexes=[{'columns': ['issue_hk'], 'unique': true}]) }}
-- The current version of every issue that still exists, with its current context.
with issue as (
    select distinct on (issue_hk) * from {{ ref('sat_issue_app') }} order by issue_hk, load_date desc
), context as (
    select * from {{ latest(ref('eff_sat_issue_context'), 'issue_hk') }} e
)
select
    i.issue_hk, h.issue_number, i.issue_id,
    l.department_hk, l.room_hk, l.category_hk, l.person_hk,
    i.priority, i.status, i.estimated_cost, i.requested_budget, i.duplicate_of, i.has_media,
    i.created_at, i.resolved_at, i.closed_at
from issue i
join {{ ref('hub_issue') }} h using (issue_hk)
join context c using (issue_hk)
join {{ ref('link_issue_context') }} l on l.issue_context_hk = c.issue_context_hk
where not i.is_deleted
