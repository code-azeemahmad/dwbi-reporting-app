select
    {{ hash_key(['issue_number']) }} as issue_hk,
    {{ hash_key(['department_id']) }} as department_hk,
    {{ hash_key(['room_id']) }} as room_hk,
    {{ hash_key(['category_id']) }} as category_hk,
    {{ hash_key(['reporter']) }} as person_hk,
    {{ hash_key(['issue_number', 'department_id', 'room_id', 'category_id', 'reporter']) }} as issue_context_hk,
    *
from {{ source('lakehouse', 'issues') }}
