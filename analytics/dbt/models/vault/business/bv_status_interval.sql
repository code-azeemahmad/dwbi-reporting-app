{{ config(indexes=[{'columns': ['issue_hk']}]) }}
-- How long each issue stayed in each status; finished_at is empty for the current one.
-- Events that were removed from the application stay in the vault but do not count here.
select
    s.status_change_hk, s.event_id, s.issue_hk, s.old_status, s.new_status as status,
    s.changed_at as started_at,
    lead(s.changed_at) over (partition by s.issue_hk order by s.changed_at, s.event_id) as finished_at
from {{ ref('link_status_change') }} s
where s.issue_hk in (select issue_hk from {{ ref('bv_issue_current') }})
    and exists (select 1 from {{ ref('stg_status_change') }} c where c.status_change_hk = s.status_change_hk)
