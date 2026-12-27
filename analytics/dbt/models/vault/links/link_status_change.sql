-- Non-historised link: a status change is an event that never changes afterwards.
select
    status_change_hk, issue_hk, person_hk, event_id, old_status, new_status, changed_at,
    {{ load_columns('app') }}
from {{ ref('stg_status_change') }} s
{% if is_incremental() %}
where not exists (select 1 from {{ this }} t where t.status_change_hk = s.status_change_hk)
{% endif %}
