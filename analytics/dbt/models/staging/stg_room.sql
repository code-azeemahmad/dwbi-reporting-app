select
    {{ hash_key(['room_id']) }} as room_hk,
    {{ hash_key(['department_id']) }} as department_hk,
    {{ hash_key(['room_id', 'department_id']) }} as room_department_hk,
    *
from {{ source('lakehouse', 'rooms') }}
