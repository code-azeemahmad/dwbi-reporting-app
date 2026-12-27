-- Type 1: a corrected category name applies to all issues.
with latest as (
    select distinct on (category_hk) * from {{ ref('sat_category_app') }} order by category_hk, load_date desc
)
select row_number() over (order by l.name, h.category_id)::int as category_key,
    h.category_id, l.name as category_name, l.is_financial, l.is_active
from latest l join {{ ref('hub_category') }} h using (category_hk)
