select issue_number, date_key from {{ ref('fct_open_issue_daily') }} group by 1, 2 having count(*) > 1
