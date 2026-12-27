-- People appear only as a pseudonym: enough to count reporters, not to name them.
with latest as (
    select distinct on (person_hk) * from {{ ref('sat_person_app') }} order by person_hk, load_date desc
)
select row_number() over (order by h.person)::int as reporter_key,
    h.person as reporter_pseudonym, l.role as reporter_role, l.is_sample
from latest l join {{ ref('hub_person') }} h using (person_hk)
