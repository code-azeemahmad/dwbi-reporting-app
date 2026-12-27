-- The star schema has exactly the issues of the application, with the same status.
select coalesce(s.issue_number, f.issue_number) as issue_number
from {{ source('lakehouse', 'issues') }} s
full join (
    select issue_number, status from {{ ref('fct_issue_lifecycle') }} join {{ ref('dim_status') }} using (status_key)
) f on f.issue_number = s.issue_number
where s.status is distinct from f.status
