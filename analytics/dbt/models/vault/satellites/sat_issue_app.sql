{% set columns = ['issue_id', 'priority', 'status', 'estimated_cost', 'requested_budget', 'duplicate_of',
                  'has_media', 'created_at', 'resolved_at', 'closed_at', 'is_deleted'] %}
-- Every version of an issue, including the moment it disappeared from the application.
with incoming as (
    select issue_hk, {{ columns[:-1] | join(', ') }}, false as is_deleted
    from {{ ref('stg_issue') }}
)
{% if is_incremental() %}
, latest as (
    select distinct on (issue_hk) * from {{ this }} order by issue_hk, load_date desc
), deleted as (
    select issue_hk, {{ columns[:-1] | join(', ') }}, true as is_deleted
    from latest l
    where not l.is_deleted and not exists (select 1 from incoming i where i.issue_hk = l.issue_hk)
), candidates as (
    select * from incoming union all select * from deleted
)
{% else %}
, candidates as (select * from incoming)
{% endif %}
, hashed as (
    select *, {{ hash_diff(columns) }} as hash_diff from candidates
)
select h.*, {{ load_columns('app') }}
from hashed h
{% if is_incremental() %}
left join latest l on l.issue_hk = h.issue_hk
where l.hash_diff is distinct from h.hash_diff
{% endif %}
