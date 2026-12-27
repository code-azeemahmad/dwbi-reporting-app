-- Point-in-time table: for each period, which version of each satellite applied to a room.
-- The two sources change on their own dates; this lines them up.
with app as (
    select room_hk, load_date,
        case when row_number() over w = 1 then '{{ var("beginning_of_time") }}'::timestamptz else load_date end as valid_from
    from {{ ref('sat_room_app') }}
    window w as (partition by room_hk order by load_date)
), register_loads as (
    -- A corrected file can repeat a date: the last load wins.
    select distinct on (room_hk, effective_date) room_hk, effective_date, load_date, hash_diff
    from {{ ref('sat_room_register') }}
    order by room_hk, effective_date, load_date desc
), register_versions as (
    -- A register version that repeats the previous one is not a change to the room.
    select * from (
        select *, lag(hash_diff) over (partition by room_hk order by effective_date) as previous_hash
        from register_loads
    ) r where previous_hash is distinct from hash_diff
), register as (
    select room_hk, effective_date, load_date,
        case when row_number() over (partition by room_hk order by effective_date) = 1
            then '{{ var("beginning_of_time") }}'::timestamptz
            else effective_date::timestamp at time zone '{{ var("campus_timezone") }}' end as valid_from
    from register_versions
), points as (
    select room_hk, valid_from from app
    union
    select room_hk, valid_from from register where room_hk in (select room_hk from app)
)
select
    p.room_hk,
    p.valid_from,
    coalesce(lead(p.valid_from) over (partition by p.room_hk order by p.valid_from),
             '{{ var("end_of_time") }}'::timestamptz) as valid_to,
    a.load_date as app_load_date,
    r.effective_date as register_effective_date,
    r.load_date as register_load_date
from points p
left join lateral (
    select load_date from app where app.room_hk = p.room_hk and app.valid_from <= p.valid_from
    order by app.valid_from desc limit 1
) a on true
left join lateral (
    select effective_date, load_date from register
    where register.room_hk = p.room_hk and register.valid_from <= p.valid_from
    order by register.valid_from desc limit 1
) r on true
