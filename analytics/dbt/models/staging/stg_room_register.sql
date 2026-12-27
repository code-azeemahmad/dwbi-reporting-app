-- The register knows rooms by name only, so it is matched to the application's room here.
select
    {{ hash_key(['r.room_id']) }} as room_hk,
    r.room_id,
    g.*
from {{ source('lakehouse', 'room_register') }} g
left join {{ source('lakehouse', 'departments') }} d on d.code = g.department_code
left join {{ source('lakehouse', 'rooms') }} r
    on r.department_id = d.department_id and r.building = g.building and r.room_number = g.room_number
