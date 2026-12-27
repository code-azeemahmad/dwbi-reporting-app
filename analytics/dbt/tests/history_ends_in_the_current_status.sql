select i.issue_number, i.status, b.status as last_status
from {{ ref('bv_issue_current') }} i
left join {{ ref('bv_status_interval') }} b on b.issue_hk = i.issue_hk and b.finished_at is null
where b.status is distinct from i.status
