{{ config(indexes=[{'columns': ['department_key'], 'unique': true}]) }}
-- Type 2: a renamed department keeps its old name on older issues.
with versions as (
    select h.department_id, s.code, s.name, s.is_active,
        case when row_number() over w = 1 then '{{ var("beginning_of_time") }}'::timestamptz else s.load_date end as valid_from,
        coalesce(lead(s.load_date) over w, '{{ var("end_of_time") }}'::timestamptz) as valid_to,
        row_number() over w as version
    from {{ ref('sat_department_app') }} s
    join {{ ref('hub_department') }} h using (department_hk)
    window w as (partition by s.department_hk order by s.load_date)
)
select
    row_number() over (order by code, department_id, version)::int as department_key,
    department_id, code as department_code, name as department_name, is_active,
    valid_from, valid_to, valid_to = '{{ var("end_of_time") }}'::timestamptz as is_current, version::int
from versions
