{{ config(indexes=[{'columns': ['room_key'], 'unique': true}, {'columns': ['department_id']}]) }}
-- Type 2: combines the application (name, building) with the register (type, capacity).
with versions as (
    select h.room_id, hd.department_id, a.building, a.floor, a.floor_number, a.room_number, a.room_name,
        coalesce(r.room_type, 'Unknown') as room_type, r.capacity, r.area_sqft, a.is_active,
        p.valid_from, p.valid_to,
        row_number() over (partition by p.room_hk order by p.valid_from) as version
    from {{ ref('pit_room') }} p
    join {{ ref('hub_room') }} h on h.room_hk = p.room_hk
    join {{ latest(ref('eff_sat_room_department'), 'room_hk') }} e on e.room_hk = p.room_hk
    join {{ ref('link_room_department') }} l on l.room_department_hk = e.room_department_hk
    join {{ ref('hub_department') }} hd on hd.department_hk = l.department_hk
    join {{ ref('sat_room_app') }} a on a.room_hk = p.room_hk and a.load_date = p.app_load_date
    left join {{ ref('sat_room_register') }} r
        on r.room_hk = p.room_hk and r.effective_date = p.register_effective_date
        and r.load_date = p.register_load_date
)
select
    row_number() over (order by department_id, building, floor_number, room_number, room_id, version)::int as room_key,
    room_id, department_id, building, floor, floor_number::int, room_number, room_name,
    building || ' · ' || room_number as room_label,
    room_type, capacity::int, area_sqft::int,
    case when capacity is null then 'Unknown' when capacity < 40 then 'Under 40 seats'
        when capacity < 80 then '40 to 79 seats' else '80 seats or more' end as capacity_band,
    is_active, valid_from, valid_to,
    valid_to = '{{ var("end_of_time") }}'::timestamptz as is_current, version::int
from versions
union all
-- Department-wide requests have no room.
select -1, null, null, 'No room', 'No room', null, 'No room', null, 'No room', 'No room', null, null, 'No room',
    true, '{{ var("beginning_of_time") }}'::timestamptz, '{{ var("end_of_time") }}'::timestamptz, true, 1
