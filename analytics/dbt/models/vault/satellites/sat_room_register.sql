{% set columns = ['room_type', 'capacity', 'area_sqft'] %}
-- The register dates its own versions. Each dated version is compared with what was last
-- loaded for that same date, so a correction, and undoing it, are both kept.
with incoming as (
    select room_hk, effective_date, {{ columns | join(', ') }}, {{ hash_diff(columns) }} as hash_diff
    from {{ ref('stg_room_register') }}
    where room_hk is not null
)
{% if is_incremental() %}
, latest as (
    select distinct on (room_hk, effective_date) room_hk, effective_date, hash_diff
    from {{ this }} order by room_hk, effective_date, load_date desc
)
{% endif %}
select i.*, {{ load_columns('room_register') }}
from incoming i
{% if is_incremental() %}
left join latest l on l.room_hk = i.room_hk and l.effective_date = i.effective_date
where l.hash_diff is distinct from i.hash_diff
{% endif %}
