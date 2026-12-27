select
    {{ hash_key(['event_id']) }} as status_change_hk,
    {{ hash_key(['issue_number']) }} as issue_hk,
    {{ hash_key(['actor']) }} as person_hk,
    *
from {{ source('lakehouse', 'status_changes') }}
