{{ config(indexes=[{'columns': ['department_id', 'started_date_key']}]) }}
-- Transaction fact from a different business process (repairs), sharing the same dimensions.
with latest as (
    select distinct on (work_order_hk) * from {{ ref('sat_work_order') }} order by work_order_hk, load_date desc
)
select
    w.work_order_no, i.issue_number, i.department_id,
    i.department_key, i.room_key, i.category_key, v.vendor_key,
    {{ date_key('s.started_on') }} as started_date_key, {{ date_key('s.completed_on') }} as completed_date_key,
    1 as work_order_count, s.labour_cost, s.material_cost, s.labour_cost + s.material_cost as total_cost,
    s.completed_on - s.started_on as days_taken
from latest s
join {{ ref('hub_work_order') }} w on w.work_order_hk = s.work_order_hk
-- Only the current issue and vendor of an order, and only orders still in the source.
join {{ latest(ref('eff_sat_work_order_issue'), 'work_order_hk') }} e on e.work_order_hk = s.work_order_hk and e.is_active
join {{ ref('link_work_order_issue') }} l on l.work_order_issue_hk = e.work_order_issue_hk
join {{ ref('hub_issue') }} hi on hi.issue_hk = l.issue_hk
join {{ ref('hub_vendor') }} hv on hv.vendor_hk = l.vendor_hk
join {{ ref('dim_vendor') }} v on v.vendor_name = hv.vendor
join {{ ref('fct_issue_lifecycle') }} i on i.issue_number = hi.issue_number
